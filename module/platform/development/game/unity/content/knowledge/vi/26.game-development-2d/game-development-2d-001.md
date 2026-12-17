# Tổ chức sprite, sorting layer và thứ tự hiển thị trong Unity

Trong một game 2D nhìn từ trên xuống, nhân vật đi **sau một cái cây** khi đứng ở phía trên gốc cây và đi **trước cái cây** khi bước xuống phía dưới. Cùng lúc đó, đôi mắt, vũ khí và bóng của nhân vật phải giữ thứ tự tương đối, dù nhân vật đi ngang qua một NPC khác. Nếu chỉ tăng trục Z hoặc chỉnh `Order in Layer` tùy hứng cho từng sprite, cảnh có thể đúng ở một góc nhưng sai khi đối tượng di chuyển.

Bài thuộc chương **Phát triển 2D** của **GAME_UNITY**, kết nối việc tổ chức Scene, GameObject/prefab, C# và MonoBehaviour, hình ảnh, physics 2D, camera, quản lý tài nguyên và đo hiệu năng trên thiết bị phát hành. Trọng tâm là thiết lập **SpriteRenderer, Sorting Layers, SortingGroup và quy tắc hiển thị nhất quán**. Ví dụ chính dùng game 2D top-down có trục Y hướng lên; các trường hợp platformer, Tilemap, particle, UI và Sprite Mask được phân biệt riêng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Sorting Layer**, **Order in Layer**, **GameObject Layer**, tọa độ Z và thứ tự vẽ của camera.
2. Thiết kế hệ Sorting Layers rõ vai trò cho nền, mặt đất, nhân vật, vật thể che khuất và hiệu ứng.
3. Dùng `SortingGroup` để giữ các sprite con của một prefab nhân vật được xếp như **một thực thể** trước các thực thể khác.
4. Giải thích việc dùng **pivot ở chân**, `Sprite Sort Point` và **Transparency Sort Mode/Axis** trong game top-down.
5. Viết C# tính `sortingOrder` theo Y của điểm chân với giới hạn giá trị và tránh cập nhật vô ích.
6. Kiểm tra trường hợp đặc biệt: Tilemap Renderer, ParticleSystem, Sprite Mask, Canvas/UI và nhiều camera.
7. Phát hiện lỗi thứ tự hiển thị bằng Inspector/Frame Debugger và kiểm tra hiệu năng overdraw, batching trên thiết bị đích.

## 2. SpriteRenderer vẽ sprite như thế nào?

Một GameObject có `SpriteRenderer` hiển thị sprite bằng material/shader và texture tương ứng. Với sprite có alpha, phần trong suốt cho phép thấy những đối tượng được vẽ trước đó; **kết quả cuối cùng phụ thuộc thứ tự các lượt vẽ**.

Trong các hệ render 2D thông dụng, hai thuộc tính đầu tiên cần thiết kế có chủ đích là:

| Thuộc tính | Nơi xem | Ý nghĩa |
| --- | --- | --- |
| **Sorting Layer** | `SpriteRenderer > Sorting Layer` | Nhóm thứ tự hiển thị do dự án định nghĩa; lớp cao hơn thường vẽ phía trước lớp thấp hơn. |
| **Order in Layer** | `SpriteRenderer > Order in Layer` | Thứ tự **bên trong cùng Sorting Layer**; giá trị lớn hơn thường vẽ phía trước. |
| **Sorting Group** | Component `SortingGroup` trên root | Gộp các Renderer con thành một nhóm xếp trước–sau so với các nhóm/Renderer khác. |
| **Transform.position.z** | `Transform` | Khoảng cách theo trục Z có thể ảnh hưởng khi các tiêu chí ưu tiên khác bằng nhau, tùy camera/render pipeline. |
| **Camera/Transparency Sort** | Graphics/Camera/Renderer configuration | Cách xử lý các đối tượng transparent có cùng mức ưu tiên và xác định trục khoảng cách. |

Ví dụ trên **cùng Sorting Layer**:

~~~text
Order in Layer = -20  -> Bóng của nhân vật
Order in Layer =   0  -> Thân nhân vật
Order in Layer = +10  -> Đôi mắt
Order in Layer = +20  -> Vũ khí ở trước thân
~~~

Các giá trị trên là **quy ước nội bộ của prefab**. Chúng không tự giải quyết việc toàn bộ nhân vật đi trước hay sau gốc cây — vấn đề đó thuộc **thứ tự của nhóm nhân vật so với môi trường**.

### 2.1. Đừng nhầm Sorting Layer với GameObject Layer

| Loại layer | Mục đích chính | Ví dụ |
| --- | --- | --- |
| **Sorting Layer** | Quyết định thứ tự hiển thị của các Renderer phù hợp. | `Background`, `Ground`, `WorldObjects`, `ForegroundFX` |
| **GameObject Layer** | Camera culling mask, physics layer collision matrix, raycast/filter và các hệ khác. | `Player`, `Enemy`, `WorldCollision` |
| **Tilemap Layer/Cell** | Phân chia dữ liệu tile trong Tilemap/Grid; Tilemap Renderer có sorting riêng. | `GroundTilemap` và `ObstacleTilemap` |

Đặt `GameObject.layer = Player` **không** làm sprite tự vẽ phía trước tất cả enemy. Và một SpriteRenderer ở Sorting Layer `WorldObjects` vẫn có thể dùng GameObject Layer `Enemy` cho Physics2D.Raycast hoặc camera culling.

### 2.2. Sorting Layer và Order không phải toàn bộ thuật toán render

Render queue của shader/material, camera, transparency sort, sorting group, vị trí hình học và cài đặt từng render pipeline cũng có thể ảnh hưởng. Với hai sprite dùng **shader transparent tương thích, cùng camera và cùng điều kiện render**, Sorting Layer/Order là công cụ thiết kế thứ tự dễ kiểm soát nhất.

Không nên cố sửa mọi trường hợp bằng `transform.position.z`: trục Z còn liên quan đến camera clipping, collider, parallax và các hệ đồ họa khác. Trong một scene top-down, giữ Z nhất quán giúp lỗi sorting dễ tái hiện.

## 3. Lập kế hoạch Sorting Layers trước khi làm prefab

Mở **Edit > Project Settings > Tags and Layers** (đường dẫn có thể khác theo phiên bản Editor), tìm mục **Sorting Layers**, thêm và sắp xếp các layer từ phía sau tới phía trước.

Ví dụ cho `Forest2D`:

| Thứ tự lớp từ sau tới trước | Tên Sorting Layer | Nội dung |
| ---: | --- | --- |
| 1 | `Background` | Bầu trời, nền xa, parallax không cần xen vào thế giới. |
| 2 | `Ground` | Đất, đường đi, tile nền dưới chân mọi nhân vật. |
| 3 | `WorldObjects` | Player, NPC, cây, tảng đá, đồ vật cần xếp trước–sau theo Y. |
| 4 | `ForegroundFX` | Hiệu ứng **cố ý luôn ở phía trước** toàn bộ WorldObjects. |

**Điểm quan trọng:** không đặt tất cả cây vào `ForegroundFX` nếu người chơi phải đi **trước cây** trong một số tình huống. Cây và nhân vật cần thay đổi thứ tự tương đối phải cùng một **nhóm sắp xếp động** (ví dụ `WorldObjects`), hoặc có cấu trúc tách phần gốc/tán rõ ràng.

Tạo Sorting Layer ở cấp dự án rồi dùng **đúng tên** trên Renderer; Unity không tự tạo layer mới khi script gán một chuỗi bất kỳ. Tên rõ ràng giúp người thiết kế Scene biết layer nào dành cho thứ tự cố định và layer nào dành cho chiều sâu theo Y.

### 3.1. Quy ước cho prefab trong cùng một layer

~~~text
Scene: Forest2D
├── Background   (SpriteRenderer: Background, order 0)
├── Ground       (TilemapRenderer: Ground, order 0)
├── World
│   ├── TreeA    (SpriteRenderer: WorldObjects, order theo chân cây)
│   ├── Player   (SortingGroup: WorldObjects, order theo chân)
│   └── NPC      (SortingGroup: WorldObjects, order theo chân)
└── ForegroundFX (ParticleSystem: ForegroundFX, order 0)
~~~

Vật thể world đứng yên như cây vẫn có thể có **sortingOrder tính trước** từ tọa độ chân; các nhân vật thay đổi Y thì cập nhật order trong lúc di chuyển. Để tránh hai hệ tranh chấp, thống nhất **một component chịu trách nhiệm thứ tự toàn prefab**.

## 4. SortingGroup: nhân vật nhiều sprite nhưng chỉ một vị trí chiều sâu

Prefab nhân vật thường chứa nhiều Renderer:

~~~text
PlayerRoot  (SortingGroup: WorldObjects, order động)
├── PhysicsBody (Rigidbody2D + Collider2D; không quyết định sorting)
├── FeetAnchor  (Transform tại điểm chân)
├── Shadow      (SpriteRenderer, order -20)
├── Body        (SpriteRenderer, order   0)
├── Eyes        (SpriteRenderer, order +10)
└── Weapon      (SpriteRenderer, order +20)
~~~

Khi không có SortingGroup, mỗi Renderer con có thể được xếp riêng với Renderer của NPC hoặc cây:

~~~text
Kết quả sai có thể gặp:
  mắt Player ở trước cây
  nhưng thân Player lại ở sau cây
  và vũ khí bị chen vào giữa các sprite của NPC
~~~

Gắn **`SortingGroup`** vào `PlayerRoot` giúp các SpriteRenderer con được tổ chức như một **nhóm** khi so với vật thể bên ngoài. Khi một actor đi ra sau cây, **cả nhóm actor** ở sau cây; bên trong nhóm, thứ tự Shadow → Body → Eyes → Weapon vẫn được bảo toàn theo cách đã thiết lập.

| Cấp cấu trúc | Thuộc tính quyết định |
| --- | --- |
| So Player với NPC/cây khác | `SortingGroup.sortingLayerID` và `SortingGroup.sortingOrder` của Player. |
| So Body với Eyes trong Player | Sorting Layer/Order của từng SpriteRenderer **trong cùng group**. |
| Trật tự nhiều nhóm lồng nhau | Quan hệ SortingGroup cha/con; cần kiểm tra hierarchy trên prefab thật. |

Nếu vũ khí hoặc hiệu ứng **bắt buộc phải xen qua các vật thể ngoài Player độc lập với thân**, đừng đặt nó trong cùng SortingGroup mà không xem lại yêu cầu. Có thể dùng một nhóm/render layer riêng, nhưng phải chủ động xử lý trường hợp vũ khí còn ở trước cây trong khi Player đã vào sau cây.

### 4.1. SortingGroup không thay việc cấu hình từng Renderer

Các sprite con vẫn cần thứ tự nội bộ. `SortingGroup` **không tự đoán** sprite nào là bóng, tay hay vũ khí. Nên quy định:

- Bóng: order âm, ví dụ `-20`.
- Thân: `0`.
- Chi tiết mặt: `+10`.
- Phần cần hiển thị trước thân: `+20`.

Lưu ý Animator hoặc một script khác có thể đang ghi `sortingOrder`/`sortingLayerID` của sprite con; nếu thứ tự nhảy bất thường khi chuyển animation, kiểm tra animation curves và script sở hữu giá trị đó.

## 5. Sắp xếp theo tọa độ Y trong game top-down

Với game nhìn từ trên xuống và Y world tăng về phía xa, quy tắc phổ biến là:

> **Đối tượng có chân ở Y thấp hơn được vẽ phía trước đối tượng có chân ở Y cao hơn.**

Nếu dùng `Order in Layer`, ta có thể chọn:

\[
\mathrm{sortingOrder} =
\mathrm{baseOrder} -
\operatorname{round}(Y_{\mathrm{feet}}\times S)
\]

Trong đó `S` là số bước order trên một đơn vị world. Ví dụ `baseOrder = 0` và `S = 10`:

| Feet world Y | Sorting order | Kết quả tương đối trên cùng WorldObjects |
| ---: | ---: | --- |
| +3 | -30 | Ở phía sau |
| +1 | -10 | Sau nhân vật có Y = 0 |
| 0 | 0 | Mốc |
| -2 | +20 | Ở phía trước |

**Chỉ dùng công thức này cho chính sách Y-depth của game**; platformer nhìn ngang thường có lớp nền/nhân vật/foreground cố định và không cần cập nhật order theo độ cao lúc nhân vật nhảy.

### 5.1. Điểm chân quan trọng hơn tâm sprite

Một sprite cây có chiều cao 4 đơn vị nhưng **gốc cây** nằm ở `Y = 0`. Nếu lấy tọa độ **tâm hình** thay vì gốc, cây có thể đè lên nhân vật dù nhân vật đã bước xuống phía trước gốc.

Có hai hướng cần phân biệt:

1. **Đặt pivot của Sprite tại chân** bằng Sprite Editor và cấu hình `SpriteRenderer.spriteSortPoint = Pivot` khi dùng cơ chế transparency sorting dựa trên vị trí.
2. **Tạo `FeetAnchor` riêng** trên prefab và dùng nó để tính `SortingGroup.sortingOrder` bằng script như mục 6. Hướng này không phụ thuộc việc animator đổi sprite có kích thước khác nhau.

Không nhất thiết cần dùng **cả hai** trên cùng một đối tượng: nếu script đang áp order rõ ràng, trục transparency sort thường chỉ có vai trò xử lý các **trường hợp đồng order**. Chọn một chính sách chính, ghi vào convention của dự án.

### 5.2. Transparency Sort Mode/Axis

Trong **Project Settings > Graphics** hoặc cài đặt Camera/Renderer tương ứng phiên bản Unity, có thể thấy **Transparency Sort Mode** với lựa chọn mặc định, Perspective, Orthographic hoặc **Custom Axis**. Với một số scene 2D top-down, trục sắp xếp tùy chỉnh theo Y có thể hữu ích:

~~~csharp
using UnityEngine;

public sealed class TopDownCameraSortSetup : MonoBehaviour
{
    [SerializeField] private Camera targetCamera;

    private void Awake()
    {
        if (targetCamera == null)
            targetCamera = GetComponent<Camera>();

        if (targetCamera == null) return;

        targetCamera.transparencySortMode =
            TransparencySortMode.CustomAxis;
        targetCamera.transparencySortAxis = Vector3.up;
    }
}
~~~

Đây là **cấu hình thử nghiệm**, không phải bảo đảm mọi cảnh sẽ tự có thứ tự mong muốn: hướng trục/camera, pivot, Sorting Group, thứ tự layer và pipeline có thể tạo kết quả khác. Kiểm tra bằng cách đặt **hai sprite giao nhau, đổi vị trí Y** và quan sát cái nào vẽ trước. Nếu muốn đảo quy ước trước–sau, phải kiểm tra lại trục, không chỉ đoán dấu dựa trên tên “up”.

Trong URP 2D Renderer hoặc các pipeline tùy biến, cách cấu hình và những tiêu chí thực sự được dùng cho transparent sorting cần kiểm tra theo phiên bản. Ưu tiên giải pháp dễ kiểm chứng trong **Player build**, không chỉ Game view.

## 6. C#: tính order theo FeetAnchor một cách ổn định

Để tránh dùng công thức âm với những con số rất lớn, ta tách phép tính thành hàm thuần C# kiểm tra dữ liệu và giới hạn kết quả trong khoảng phù hợp với `sortingOrder`. Với các Renderer Unity thông thường, **Order in Layer có khoảng -32768 đến 32767**; nếu game muốn nhiều cấp độ sâu hơn, nên phân vùng bằng Sorting Layers hoặc thay thiết kế, không chỉ tăng vô hạn hệ số `S`.

### 6.1. Hàm toán học độc lập Scene

Tạo **`SpriteSortingMath.cs`**:

~~~csharp
using System;

public static class SpriteSortingMath
{
    public static int OrderFromY(
        float feetWorldY,
        int baseOrder,
        float ordersPerUnit)
    {
        if (float.IsNaN(feetWorldY) ||
            float.IsInfinity(feetWorldY))
        {
            throw new ArgumentOutOfRangeException(
                nameof(feetWorldY));
        }

        if (float.IsNaN(ordersPerUnit) ||
            float.IsInfinity(ordersPerUnit) ||
            ordersPerUnit <= 0f)
        {
            throw new ArgumentOutOfRangeException(
                nameof(ordersPerUnit));
        }

        // Round AwayFromZero giúp mốc .5 có quy tắc rõ ràng.
        double steps = Math.Round(
            (double)feetWorldY * ordersPerUnit,
            MidpointRounding.AwayFromZero);

        double wanted = (double)baseOrder - steps;

        if (wanted < short.MinValue) return short.MinValue;
        if (wanted > short.MaxValue) return short.MaxValue;
        return (int)wanted;
    }
}
~~~

Với `feetWorldY = -1.5`, `baseOrder = 0` và `ordersPerUnit = 10`, kết quả là **+15**. Dùng số nguyên theo bậc giúp thứ tự ít bị thay đổi bởi những dịch chuyển rất nhỏ và có thể test mà không cần Unity Scene.

### 6.2. Component điều khiển nhóm nhân vật

Tạo **`SpriteSortingByFeet.cs`** và gắn lên root có `SortingGroup`:

~~~csharp
using UnityEngine;
using UnityEngine.Rendering;

[RequireComponent(typeof(SortingGroup))]
public sealed class SpriteSortingByFeet : MonoBehaviour
{
    [SerializeField] private Transform feetAnchor;
    [SerializeField] private int baseOrder = 0;
    [SerializeField, Min(0.01f)]
    private float ordersPerWorldUnit = 10f;

    private SortingGroup group;
    private int lastAppliedOrder = int.MinValue;

    private void Awake()
    {
        group = GetComponent<SortingGroup>();

        if (feetAnchor == null)
        {
            Debug.LogError(
                "Chưa gán FeetAnchor cho sprite sorting.", this);
            enabled = false;
        }
    }

    private void LateUpdate()
    {
        if (feetAnchor == null) return;

        int next = SpriteSortingMath.OrderFromY(
            feetAnchor.position.y,
            baseOrder,
            ordersPerWorldUnit);

        if (next == lastAppliedOrder) return;

        group.sortingOrder = next;
        lastAppliedOrder = next;
    }
}
~~~

**Sử dụng trong Inspector:**

1. Trên prefab Player/NPC, gắn một `SortingGroup` ở root, chọn `Sorting Layer = WorldObjects`.
2. Tạo child `FeetAnchor` tại điểm chạm nền, kéo vào trường của script.
3. Giữ `baseOrder = 0` và `ordersPerWorldUnit = 10` để bắt đầu; theo dõi giá trị `SortingGroup.sortingOrder` trong Play Mode.
4. Cấu hình Renderer của Shadow, Body, Eyes, Weapon cho thứ tự **nội bộ** như mục 4.
5. Thử Player đi lên và xuống qua một cây có order cố định được tính từ Y của gốc cây.

Script dùng `LateUpdate` để lấy vị trí sau các bước motor thông thường trong `Update` và chỉ gán `sortingOrder` khi giá trị thay đổi. Nếu motor hoặc Animator thay đổi FeetAnchor trong một nhịp muộn hơn, cần quy định thứ tự cập nhật rõ ràng; **LateUpdate không tự bảo đảm thứ tự giữa mọi script cùng callback**.

**Chú ý:** với các prefab có nhiều cơ chế thay đổi vị trí, ví dụ teleport, spawn, network interpolation hoặc Rigidbody2D interpolation, test xem điểm chân được cập nhật đúng nhịp. Đừng để một script khác tiếp tục ghi `group.sortingOrder` trên cùng instance.

### 6.3. Giới hạn của Y-sorting

Y-sorting theo một điểm chân giả định mỗi thực thể có **một mốc chiều sâu**. Nó phù hợp cho người, thùng, cây đơn giản trong top-down; không đủ với một cây có tán rộng vừa che nhân vật ở phần trên vừa cần để một nhánh cây vẽ phía sau người ở một khu vực khác.

Khi đối tượng phức tạp:

- Chia đồ vật thành các sprite có mục đích rõ ràng, ví dụ **gốc cây** thuộc WorldObjects còn **tán che** có quy tắc sắp xếp/occlusion riêng.
- Tạo Sprite Mask hoặc shader hiệu ứng che phù hợp nếu muốn nhân vật mờ đi khi vào sau vật cản.
- Đừng dùng trùng nhiều SortingGroup lồng nhau nếu chưa xác định rõ ai sở hữu thứ tự của từng nhóm.

## 7. Tilemap và thứ tự hiển thị

`TilemapRenderer` có Sorting Layer và Order in Layer tương tự các Renderer dùng để vẽ tile; tuy nhiên nó còn có **Mode** quyết định cách gom các tile để render.

| Cấu hình | Phù hợp | Điểm cần kiểm |
| --- | --- | --- |
| **Chunk** | Tilemap lớn, nhiều tile cùng loại cần render hiệu quả. | Tile có thể được gom trong chunk; không giả định từng tile luôn xen chính xác với sprite ngoài Tilemap. |
| **Individual** | Cần xét riêng từng tile khi trộn với sprite/Renderer khác. | Có thể tốn nhiều công việc render hơn; cần đo trên thiết bị. |
| **Sorting Layer/Order của TilemapRenderer** | Nền, đồ trang trí hoặc tile vật cản. | Cần sắp xếp Tilemap tương quan với Player/NPC và các Tilemap khác. |

Ví dụ cấu trúc:

~~~text
Grid
├── GroundTilemap      (Ground, order 0, Chunk)
├── FloorDetailTilemap (Ground, order 10, Chunk)
└── TreeTilemap        (WorldObjects, mode phù hợp việc xen Player)

Player                 (SortingGroup, WorldObjects, order theo FeetAnchor)
~~~

Nếu một tile cây phải nằm sau Player ở Y thấp và trước Player ở Y cao, nhưng toàn bộ TreeTilemap đang được vẽ như những chunk lớn, hãy kiểm tra **Tilemap Renderer Mode** hoặc cân nhắc đưa cây tương tác thành prefab SpriteRenderer/SortingGroup riêng. Không cần đổi mọi Tilemap sang Individual chỉ để sửa một loại cây.

**Physics2D độc lập với sorting:** `TilemapCollider2D`/`CompositeCollider2D` xác định va chạm, không tự thay đổi thứ tự hiển thị. Một Tilemap có thể vẽ phía sau Player nhưng vẫn có Collider chặn đường nếu Layer Collision Matrix cho phép.

## 8. ParticleSystem, Sprite Mask và UI Canvas

### 8.1. Particle/VFX thuộc world hay luôn phủ lên trên?

`ParticleSystemRenderer` có thuộc tính sorting liên quan khi dùng material/renderer phù hợp. Một hiệu ứng bụi dưới chân thường cần xuất hiện gần nhân vật, trong khi flash khi trúng đòn có thể cần luôn ở foreground.

- **Bụi đi bộ**: cân nhắc nằm trong SortingGroup hoặc một group riêng với order gần chân, tùy yêu cầu xen vào môi trường.
- **Hiệu ứng UI phản hồi**: nên thuộc Canvas/UI phù hợp, không chỉ ép order của SpriteRenderer lên rất cao.
- **VFX có shader đặc biệt**: render queue, blend mode và pipeline có thể ảnh hưởng; chỉ đổi Sorting Layer có thể chưa đủ.

Đừng cho mọi hiệu ứng vào `ForegroundFX` nếu gameplay yêu cầu chúng bị cây/tường che.

### 8.2. Sprite Mask

`SpriteMask` dùng để giới hạn vùng hiển thị của SpriteRenderer có thiết lập **Mask Interaction** phù hợp, chẳng hạn **Visible Inside Mask** hoặc **Visible Outside Mask**. Trong những cấu hình có phạm vi sorting của mask, cần kiểm tra các tùy chọn **Custom Range**, Sorting Layer và Order của mask/Renderer.

Ví dụ: một nhân vật bước vào bụi rậm và chỉ để lộ phần đầu. Có thể cần một mask cùng geometry/animation nhất quán; tăng `sortingOrder` của nhân vật không thể thay việc mask một vùng cụ thể.

### 8.3. UI Canvas không phải SpriteRenderer

| Canvas Render Mode | Quy tắc cần nhớ |
| --- | --- |
| **Screen Space - Overlay** | UI được dựng theo cơ chế overlay, không thể chỉ tăng `SpriteRenderer.sortingOrder` để ép sprite trong world vượt lên trên nó. |
| **Screen Space - Camera** | Canvas dùng camera; xem Camera, Sorting Layer/Order của Canvas và cấu hình render phù hợp. |
| **World Space** | Canvas là đối tượng trong thế giới; thứ tự còn phụ thuộc camera, material/depth và cấu hình Canvas. |

Với Canvas lồng nhau, thuộc tính `Override Sorting` và thứ tự của Canvas con có thể ảnh hưởng UI. Khi mục tiêu là một **mũi tên chỉ đường trên đầu NPC**, hãy quyết định nó thuộc **SpriteRenderer trong world** hay **UI Canvas** trước khi chọn cách sắp xếp; đừng trộn ngẫu nhiên hai hệ.

## 9. Các lưu ý về camera, ánh sáng 2D và hiệu năng

### 9.1. Camera và parallax

Camera **Orthographic** thường dùng cho 2D, nhưng không phải mọi game 2D đều bắt buộc dùng nó. Một số game parallax đặt nhiều lớp ở các khoảng Z khác nhau để tạo chuyển động tương đối theo camera.

- Dùng **Sorting Layers** cho quan hệ trước–sau có ý nghĩa gameplay/thiết kế.
- Dùng **Z và camera movement** cho hiệu ứng parallax khi thật sự cần.
- Với các sprite có cùng Sorting Layer/Order, phải kiểm tra cách camera/pipeline xử lý **khoảng cách và trục transparency sorting**.
- Nếu có nhiều camera (world, minimap, UI), test thứ tự ở **đúng camera**; Camera Culling Mask và camera stacking/clear flags có thể làm một đối tượng biến mất dù sortingOrder đúng.

### 9.2. URP 2D Lighting không thay thế việc xếp lớp

Trong dự án dùng **URP 2D Renderer**, `Light2D` có thể tác động đến SpriteRenderer theo **Target Sorting Layers**, blend styles và material shader phù hợp. **Light2D target sorting layer** quyết định vùng nội dung được chiếu sáng, **không thay thế** quy tắc vẽ trước/sau của sprite.

Nếu một sprite đúng order nhưng không nhận sáng, kiểm tra Renderer Data, Light2D, shader material (ví dụ sprite lit/unlit), normal map và các lớp được light chiếu tới. Đừng tăng Order in Layer để sửa sự cố ánh sáng.

### 9.3. Đo chi phí thay vì đoán

Thứ tự hiển thị ảnh hưởng cả cảm giác thị giác lẫn hiệu năng:

- Nhiều sprite transparent chồng nhau gây **overdraw**, nhất là trên thiết bị mobile.
- Quá nhiều material/shader hoặc thay đổi sorting/group tùy tiện có thể ảnh hưởng batching/draw calls.
- Sprite Atlas giúp giảm thay đổi texture trong những điều kiện phù hợp, nhưng **không quyết định thứ tự vẽ**.
- Tilemap Chunk và Individual có trade-off; hãy kiểm tra **Frame Debugger**, CPU/GPU Profiler và bản build trên thiết bị đích.
- Khi debug, tạm tắt từng lớp/renderer để xác định ai đang che ai, sau đó khôi phục và đo lại.

## 10. Kiểm thử EditMode cho công thức Y-depth

Tạo **`SpriteSortingMathTests.cs`** trong Test Assembly EditMode dùng NUnit:

~~~csharp
using System;
using NUnit.Framework;

public sealed class SpriteSortingMathTests
{
    [Test]
    public void LowerFootY_GetsGreaterSortingOrder()
    {
        int behind = SpriteSortingMath.OrderFromY(
            2f, 0, 10f);
        int ahead = SpriteSortingMath.OrderFromY(
            -1f, 0, 10f);

        Assert.AreEqual(-20, behind);
        Assert.AreEqual(10, ahead);
        Assert.Greater(ahead, behind);
    }

    [Test]
    public void BaseOrderAndRounding_AreDeterministic()
    {
        Assert.AreEqual(115,
            SpriteSortingMath.OrderFromY(-1.5f, 100, 10f));

        Assert.AreEqual(-1,
            SpriteSortingMath.OrderFromY(0.05f, 0, 10f));
    }

    [Test]
    public void ExtremeY_IsClampedToSortingRange()
    {
        Assert.AreEqual(short.MinValue,
            SpriteSortingMath.OrderFromY(
                float.MaxValue, 0, 10f));

        Assert.AreEqual(short.MaxValue,
            SpriteSortingMath.OrderFromY(
                -float.MaxValue, 0, 10f));
    }

    [Test]
    public void InvalidInputs_AreRejected()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            SpriteSortingMath.OrderFromY(0f, 0, 0f));

        Assert.Throws<ArgumentOutOfRangeException>(() =>
            SpriteSortingMath.OrderFromY(
                float.NaN, 0, 10f));
    }
}
~~~

**Ý nghĩa test:** với cùng baseOrder và hệ số 10, feet Y = 2 ở phía sau feet Y = -1, theo quy ước top-down của bài. Unit test chỉ xác minh **phép ánh xạ số**; nó chưa kiểm chứng thứ tự draw thực khi SpriteRenderer có shader khác, nhiều camera hoặc SortingGroup/Tilemap.

Với PlayMode, kiểm tra cả **hai đối tượng có Y bằng nhau**: khi order trùng, kết quả có thể còn phụ thuộc vị trí, camera, trục transparency sorting và tiebreaker của pipeline. Nếu một object bắt buộc luôn ở trước khi cùng Y, cần có **quy ước tie-break có chủ đích**, ví dụ lệch baseOrder hoặc một layer khác, chứ không trông chờ thứ tự tạo GameObject.

## 11. Bài thực hành: Player đi vòng quanh cây

### Thiết lập Scene

1. Tạo project/Scene 2D hoặc dùng Scene 2D sẵn có, Camera Orthographic và một nền với SpriteRenderer thuộc `Background`.
2. Tạo các Sorting Layers theo thứ tự **Background → Ground → WorldObjects → ForegroundFX**.
3. Tạo Tilemap/ảnh mặt đất thuộc `Ground`; đặt một **Tree** có SpriteRenderer thuộc `WorldObjects`, pivot/anchor gần gốc cây.
4. Tạo prefab **Player** có `SortingGroup`, `FeetAnchor`, các sprite `Shadow (-20)`, `Body (0)`, `Eyes (+10)` và `Weapon (+20)`. Gắn `SpriteSortingByFeet`, `baseOrder = 0`, `ordersPerWorldUnit = 10`.
5. Đặt cây có gốc tại world `(0, 0, 0)` và gán order của nó bằng **0**. Di chuyển Player tới Y = +2, sau đó Y = -1, giữ cùng Sorting Layer.
6. Tạo NPC tương tự Player và thử cho hai nhân vật giao nhau ở các tọa độ Y khác nhau; kiểm tra thân, mắt và vũ khí không bị tách nhóm.
7. Thử đổi Tree Tilemap giữa **Chunk** và **Individual** nếu dùng tile cây, quan sát khả năng xen Player và đo draw calls.
8. Thêm một Canvas Screen Space - Overlay có nhãn HP, thử tăng sortingOrder của một SpriteRenderer lên 2000 và quan sát UI có bị đè hay không.

### Câu hỏi và đáp án

| Tình huống | Đáp án |
| --- | --- |
| Player FeetAnchor Y = +2, Tree order = 0 | Player order **-20**, được vẽ phía sau cây khi cùng `WorldObjects` và điều kiện render phù hợp. |
| Player FeetAnchor Y = -1, Tree order = 0 | Player order **+10**, được vẽ trước cây. |
| Player ở Y = 0 | Player order **0**, trùng cây; cần tie-break/chính sách rõ nếu hai sprite chồng nhau. |
| Eyes order +10, Body order 0 bên trong SortingGroup | Eyes ở phía trước Body trong nhóm, nhưng cả nhóm được so với Tree bằng thứ tự của nhóm. |
| Đổi GameObject Layer của Player thành Enemy | Không tự thay Sorting Layer hay Order in Layer. |
| Không có SortingGroup, mỗi sprite con có order riêng | Có thể bị sprite cây/NPC khác xen giữa Body/Eyes/Weapon. |
| Tăng SpriteRenderer order lên 2000 nhưng UI Overlay vẫn nằm trước | Đúng với cơ chế Screen Space - Overlay; phải giải quyết trong hệ Canvas/render mode. |
| Y rất lớn vượt phạm vi quy ước | Hàm sẽ clamp tới **-32768** hoặc **32767**; cần phân vùng/thay chính sách trước khi nhiều actor cùng bị kẹt ở biên. |

### Bài tập mở rộng

**Tình huống:** một bụi cây có sprite tán che ngang qua Player. Bạn muốn chân nhân vật bị che khi ở phía sau bụi, nhưng đầu vẫn lộ một phần. Nên tăng Order in Layer của Head lên một giá trị rất lớn không?

**Gợi ý đáp án:** Không nên làm ngay; điều đó có thể phá tính thống nhất của SortingGroup khi đi ngang các NPC khác. Hãy xác định quy tắc occlusion, cân nhắc **Sprite Mask**, tách sprite bụi thành các phần render có chủ đích hoặc điều chỉnh thiết kế hình ảnh; kiểm tra trên Scene thực tế.

## 12. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân phổ biến | Cách xử lý |
| --- | --- | --- |
| Player luôn ở trước mọi cây | Player nằm trên Sorting Layer cao hơn lớp cây. | Đưa cả hai vào `WorldObjects` nếu cần so theo Y. |
| Khi đi qua cây, mắt/vũ khí lộ ra nhưng thân bị che | Các sprite con bị xếp độc lập. | Dùng SortingGroup và thiết kế order nội bộ. |
| Đi lên lại được vẽ phía trước | Công thức Y đảo dấu so với quy ước camera/top-down. | Kiểm tra mốc Y và công thức `baseOrder - Y × scale`. |
| Đổi pivot nhưng thứ tự không đổi | Đang dùng order số cố định/script, hoặc Sprite Sort Point chưa dùng Pivot. | Xác định cơ chế sorting chính và tránh chồng chính sách. |
| Sprite bị hiển thị sai khi camera thay hướng | Transparency Sort Axis, camera hoặc Z ảnh hưởng tie-break. | Kiểm tra cùng Sorting Layer/Order và camera đang render. |
| Tilemap cây không xen đúng với Player | TilemapRenderer Chunk mode gom tile theo chunk. | Kiểm tra Individual mode/thiết kế prefab và đo performance. |
| Particle luôn che kín Player | ParticleRenderer ở Sorting Layer luôn phía trước. | Chuyển hiệu ứng về layer/world group phù hợp gameplay. |
| Sprite bị mask dù Order hợp lý | Sprite Mask và Mask Interaction/Custom Range. | Kiểm tra mask, sorting range và vùng geometry. |
| Sprite không thể đè UI Overlay | SpriteRenderer sorting và Canvas Overlay khác cơ chế. | Dùng UI Canvas phù hợp hoặc đổi kiến trúc render. |
| NPC biến mất khi bật Camera khác | Culling Mask, camera stacking, clear/depth hoặc clipping. | Kiểm tra GameObject Layer và camera đang dùng. |
| Đổi order mỗi frame vẫn giật | Nhiều script/Animator cùng ghi order, anchor bị di chuyển giữa các callback. | Chọn một owner, kiểm tra Update/LateUpdate/Animator. |
| Mobile chậm khi nhiều sprite trong suốt | Overdraw, batching/draw calls, material/atlas không phù hợp. | Dùng Frame Debugger/Profiler trong Player, giảm chồng lấn và đo lại. |

## 13. Nguyên tắc đưa vào dự án

- **Định nghĩa Sorting Layers theo mục đích**, không theo từng GameObject. Những đối tượng cần tương tác chiều sâu theo Y phải có quy ước chung.
- **Chọn một nguồn sự thật cho order động**: điểm chân, quy tắc làm tròn và một component sở hữu `sortingOrder`.
- **Dùng SortingGroup cho actor đa sprite** để giữ shadow/body/eyes/weapon theo thứ tự nội bộ khi đi qua thế giới.
- **Không nhầm render với physics**: GameObject Layer/Collider2D/TilemapCollider2D có trách nhiệm khác Sorting Layer.
- **Giữ ngoại lệ có giải thích**: UI Overlay, Sprite Mask, ForegroundFX, parallax và Tilemap Chunk có quy tắc riêng; ghi lại tại prefab/scene convention.
- **Đo trên thiết bị đích**: tránh nghĩ tăng Order in Layer là vô hại với mọi shader/material; kiểm tra overdraw, batching, CPU/GPU frame time và hiển thị trong bản build.

## Ghi nhớ

**Sorting Layer xác định nhóm trước–sau; Order in Layer phân biệt các Renderer trong nhóm; SortingGroup giúp một nhân vật nhiều sprite được xếp như một thực thể.** Với game top-down, dùng **điểm chân làm mốc chiều sâu** và chọn quy tắc Y-sorting nhất quán. Với Tilemap, Particle, Sprite Mask và UI Canvas, kiểm tra cơ chế render tương ứng trước khi thay một con số order. Khi thứ tự sai, xem lại **layer → order → group → camera/pipeline → shader/renderer** và xác nhận bằng Scene, Game view, Frame Debugger cùng bản build trên thiết bị thật.
