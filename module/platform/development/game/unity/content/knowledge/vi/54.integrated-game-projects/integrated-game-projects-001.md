# Xây dựng prototype 2D với điều khiển, vật lý và tilemap

Một prototype 2D tốt không nhất thiết có nhiều màn chơi, đồ họa đắt tiền hay hệ thống nhiệm vụ phức tạp. Điều quan trọng là người thử có thể **nhấn Play, hiểu mục tiêu, điều khiển nhân vật, va chạm với thế giới và hoàn thành một vòng chơi**. Nếu di chuyển trơn tru nhưng nhân vật xuyên tường, vật phẩm không được ghi nhận hoặc cửa thoát không mở dù đã nhặt đủ, các hệ thống chưa thực sự được tích hợp.

Bài thuộc chương **Thực hành tổng hợp** của module **GAME_UNITY** — học phát triển và phát hành trò chơi bằng Unity qua scene, GameObject/prefab, C# và MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Bạn sẽ xây một prototype **top-down 2D** tên giả định *Đảo Thạch Anh*: điều khiển một nhân vật đi trong bản đồ Tilemap, thu thập **3 tinh thể**, tránh vùng nguy hiểm làm mất máu và đến **cửa thoát**. Bài tập kết hợp hệ thống Unity có sẵn thay vì tự viết engine di chuyển hay hệ va chạm.

**Phạm vi cố định:** nhân vật di chuyển trên mặt phẳng **XY**, camera Orthographic nhìn từ trên xuống, `Rigidbody2D.gravityScale = 0`; không có nhảy, trục Z dùng cho hiển thị/render order. Đây **không phải platformer nhìn ngang**. Nếu muốn thêm nhảy và trọng lực, phải thiết kế lại điều khiển, grounded check và quy tắc vật lý thay vì chỉ bật Gravity Scale.

**Kết quả mong đợi sau bài:**

- Một scene Unity 2D chạy được trên Editor và build Player cho target đã chọn.
- Bản đồ tạo bằng **Grid + Tilemap**: sàn trang trí không chặn di chuyển và tường có **TilemapCollider2D/CompositeCollider2D**.
- Input System cho **WASD/phím mũi tên và gamepad left stick**; một `PlayerMover2D` điều khiển `Rigidbody2D` trong `FixedUpdate`.
- Ba prefab tinh thể dùng trigger để thu thập; HUD hiển thị `0/3 → 3/3`.
- Một prefab nguy hiểm gây mất máu và đưa người chơi về điểm xuất phát nếu còn mạng; khi hết máu báo thua.
- Cửa thoát chỉ cho thắng khi đủ ba tinh thể, có nút chơi lại.
- Ít nhất một unit test cho bộ đếm, một checklist PlayMode/Player và phép đo cơ bản về vật lý, GC, frame time.

Các tọa độ, số lượng và ngưỡng trong bài là **dữ kiện minh họa của bài thực hành**, không phải một benchmark hay một project Unity đã được chạy sẵn. Tên menu và một số API có thể khác theo phiên bản Unity; mã có nhánh tương thích `Rigidbody2D.linearVelocity` (Unity 6) và `velocity` (các phiên bản trước).

## 1. Chốt vòng chơi nhỏ và tiêu chí hoàn thành

Prototype có một vòng lặp duy nhất:

```mermaid
flowchart TD
    A["Mở scene, HUD hiện 0/3 và 3 máu"] --> B["Đọc Move input + Rigidbody2D di chuyển"]
    B --> C{"Nhân vật chạm gì?"}
    C -->|Wall Tilemap| D["Vật lý 2D chặn, tiếp tục điều khiển"]
    C -->|Crystal trigger| E["Tăng bộ đếm, hủy Crystal đã nhặt"]
    C -->|Hazard trigger| F{"Còn máu sau khi trừ 1?"}
    F -->|Có| G["Respawn + xóa vận tốc + bất tử ngắn"]
    F -->|Không| H["Thua, khóa input, hiện nút Chơi lại"]
    C -->|Exit trigger| I{"Đã đủ 3 Crystal?"}
    I -->|Chưa| J["Hiện gợi ý, tiếp tục tìm"]
    I -->|Rồi| K["Thắng, khóa input, hiện nút Chơi lại"]
    D --> B
    E --> B
    G --> B
    J --> B
```

**Kịch bản nghiệm thu được đánh PASS khi** người chơi dùng được cả bàn phím/gamepad, không xuyên tường, thu đúng ba vật phẩm **mỗi vật một lần**, mất một máu khi gặp bẫy và không mất liên tục ngay lúc respawn, cửa thoát chỉ thắng nếu đủ điều kiện, nút chơi lại khôi phục trạng thái ban đầu, và Player build không có exception. Vùng camera, UI và Tilemap phải vừa trong một màn chơi đủ rõ để người kiểm thử tự thao tác không cần lời hướng dẫn miệng.

### Cấu hình lab

| Thành phần | Dữ kiện mẫu | Ghi chú |
| --- | --- | --- |
| Phong cách | Top-down 2D, trục **XY**. | Không dùng Rigidbody 3D hay `OnTriggerEnter` 3D. |
| Lưới | **16 × 12 ô**, Cell Size = (1, 1, 0). | Ô có tọa độ X = 0..15, Y = 0..11. |
| Biên bản đồ | Tường ở X=0/15 và Y=0/11. | Không được có ô đi xuyên ra ngoài. |
| Spawn | Cell **(2,2)**. | Tâm ô bằng `Tilemap.GetCellCenterWorld`. |
| Tinh thể | **(3,3), (12,3), (8,8)**. | Ba prefab có trigger; không đặt trên tường. |
| Vùng nguy hiểm | Gần cell **(7,6)**. | Sprite/Collider trigger riêng, không bắt buộc Tilemap. |
| Cửa thoát | Cell **(13,9)**. | Chạm trước khi đủ tinh thể không kết thúc. |
| Máu | **3 HP**, mỗi lần chạm bẫy trừ 1. | Có khoảng miễn sát thương 0,8 giây. |
| Điều khiển | **WASD/mũi tên/gamepad**, Move Vector2. | Input System update trong Dynamic Update. |
| Vận tốc | **4 world units/giây**. | Giới hạn vector chéo tối đa 1. |
| Player target | Một desktop Player thử nghiệm; thêm mobile khi có input phù hợp. | Không coi Editor là Player performance. |

Để bảo đảm đường đi trong lab, trước hết chỉ tạo **tường bao quanh** rồi kiểm thử toàn vòng chơi. Sau khi đạt, mới thêm hai đoạn tường nội bộ nhưng **chừa lối thông**; tránh một phòng chứa vật phẩm bị cô lập khiến logic đúng vẫn không thể thắng.

## 2. Tạo project, package và bố cục thư mục

1. Tạo project bằng **2D template** của phiên bản Unity mà đội đã chọn. Đặt tên ví dụ `CrystalIsland2D` và commit `Assets/`, `Packages/`, `ProjectSettings/` cùng file `.meta`.
2. Qua **Package Manager**, xác minh có **2D Tilemap Editor** để dùng Grid/Tilemap Palette và **Input System** nếu muốn chạy mã điều khiển của bài. Phiên bản package phải tương thích Editor đang dùng; không tự chép version số bất kỳ.
3. Vào **Project Settings → Player → Active Input Handling**, dùng **Input System Package (New)** hoặc **Both** theo lựa chọn được hỗ trợ. Unity có thể yêu cầu khởi động lại Editor.
4. Tạo scene `CrystalIsland`; đặt Camera **Projection = Orthographic**, ví dụ Size = 7; Camera Z ≈ −10, nhân vật/bản đồ Z = 0. Điều chỉnh aspect ratio theo cửa sổ Game thực.
5. Bật **Visible Meta Files** và **Force Text Asset Serialization** nếu đó là workflow được Unity version hỗ trợ; tránh mất GUID prefab/tile assets khi chuyển máy.

Thư mục gợi ý:

```text
Assets/
  Art/
    Sprites/
    Tiles/
  Input/
    CrystalControls.inputactions
  Prefabs/
    Player.prefab
    Crystal.prefab
    Hazard.prefab
    Exit.prefab
  Scenes/
    CrystalIsland.unity
  Scripts/
    Core/
      GemCounter.cs
      LevelSession2D.cs
    Player/
      PlayerMover2D.cs
      PlayerInventory.cs
      PlayerHealth2D.cs
    World/
      CrystalPickup.cs
      Hazard2D.cs
      ExitPortal2D.cs
    UI/
      CrystalHud.cs
      CameraFollow2D.cs
  Tests/
    EditMode/
      GemCounterTests.cs
```

**Đây là sơ đồ tổ chức đề xuất**; các script được mô tả/viết trong bài nằm ở các mục tiếp theo. Khi thực hành, người học tạo chúng trong project của mình. Không cần tạo tất cả prefab ngay từ đầu: triển khai tuần tự **Tilemap → Move → collision → collectible → hazard → exit → HUD** để mỗi lỗi có phạm vi nhỏ.

### Quy tắc một trách nhiệm

| Component | Có trách nhiệm | Không nên tự làm |
| --- | --- | --- |
| `PlayerMover2D` | Đọc Move action, tác động `Rigidbody2D`, đặt lại vận tốc/respawn. | Tự thêm điểm, tự mở cửa, tự viết UI. |
| `GemCounter` / `PlayerInventory` | Giữ số tinh thể và phát event khi thay đổi. | Tìm Crystal prefab bằng tên, kiểm tra input. |
| `CrystalPickup` | Nhận trigger, gọi inventory, chỉ hủy khi đã nhận. | Quản lý thắng/thua toàn màn. |
| `PlayerHealth2D` / `Hazard2D` | Trừ máu có thời gian miễn sát thương; respawn hoặc thua. | Gọi trực tiếp UI của vật phẩm. |
| `ExitPortal2D` | Kiểm điều kiện số tinh thể khi có trigger. | Tự tải scene mới, đọc raw Input. |
| `LevelSession2D` | Trạng thái đang chơi/đã thắng/đã thua và Restart. | Điều khiển vật lý trực tiếp trong mọi frame. |
| `CrystalHud` | Đồng bộ UI theo state/events; panel thắng/thua. | Tính vật lý hoặc sửa GameObject từ Tilemap. |

## 3. Dựng Grid và ba Tilemap đúng vai trò

Trong Hierarchy, tạo **2D Object → Tilemap → Rectangular** (tên menu tùy phiên bản). Unity tạo `Grid` cùng một Tilemap con; đặt tên dễ hiểu và thêm các Tilemap con cần thiết:

```text
CrystalIsland (Scene)
├── Main Camera
├── World
│   └── Grid (Cell Size = 1,1,0)
│       ├── GroundTilemap     (chỉ vẽ sàn)
│       ├── DecorationTilemap (đồ trang trí, không chặn)
│       └── WallsTilemap      (có Collider 2D)
├── Player (Rigidbody2D + Collider2D + scripts)
├── Pickups
│   ├── Crystal_01
│   ├── Crystal_02
│   └── Crystal_03
├── Hazard
├── Exit
├── LevelSession
└── Canvas (HUD + win/lose panels)
```

**GroundTilemap:** dùng ô sàn có sprite, phủ 16×12 ô. Không gắn collider nếu mọi ô sàn đều đi được. **DecorationTilemap:** cỏ, đá nhỏ, vệt sáng; đồ chỉ trang trí không được có collider ngăn lối. **WallsTilemap:** dùng tile có Collider Type phù hợp, vẽ các ô biên và chướng ngại; chỉ Tilemap này làm vật cản trong lab.

### Các bước làm Palette và tô Tilemap

1. Từ sprite/texture, đặt **Texture Type = Sprite (2D and UI)**. Nếu là sprite sheet, cấu hình slicing trong **Sprite Editor** theo đúng kích thước ô.
2. Cấu hình **Pixels Per Unit (PPU)** nhất quán. Ví dụ sprite mỗi tile 32×32 px và PPU=32 sẽ có kích thước khoảng 1×1 Unity unit, khớp Grid Cell Size 1. Không trộn PPU 16/32 ngẫu nhiên khiến tile bị sai tỉ lệ.
3. Tạo Tile Palette, kéo sprites vào để Unity tạo Tile assets; lưu tại `Assets/Art/Tiles`. Đừng để assets ở thư mục Temp không được commit.
4. Chọn `GroundTilemap` rồi tô toàn bộ sàn; chọn `WallsTilemap` rồi tô tường biên; thêm một vài tile decoration sau.
5. Chọn sorting layers và **Order in Layer** để sàn ở sau, vật phẩm và Player ở trước. Ví dụ Ground=0, Decoration=1, Player=5, Item=6; khi muốn tường che nửa trên nhân vật, cần thiết kế thêm sorting theo Y hoặc sprite layering. Một con số order không bảo đảm mọi kiểu game top-down đều hiển thị đúng.
6. Dùng Scene view kiểm tra Tilemap **Position/Rotation/Scale** và Pivot đồng nhất; tránh scale cả Grid khiến mã spawn theo cell center không còn khớp kích thước collider dự kiến.

### Đặt prefab tại đúng tâm ô

`Grid.CellToWorld(cell)` thường trả vị trí theo góc/điểm gốc của cell tùy layout, không phải tâm ô. Với Tilemap, dùng:

```csharp
using UnityEngine;
using UnityEngine.Tilemaps;

public sealed class CellMarkerExample : MonoBehaviour
{
    [SerializeField] private Tilemap groundTilemap;
    [SerializeField] private Transform exampleCrystal;

    [ContextMenu("Move Example Crystal To Cell 3,3")]
    private void MoveExample()
    {
        Vector3 center = groundTilemap.GetCellCenterWorld(
            new Vector3Int(3, 3, 0));
        center.z = exampleCrystal.position.z;
        exampleCrystal.position = center;
    }
}
```

Đây là **tool minh họa** thao tác trong Editor, không phải một hệ runtime cần gắn cho mỗi tinh thể. Nếu prefab có pivot lệch, hãy chỉnh pivot/Sprite Renderer hoặc thêm child visual, thay vì cộng một offset bí ẩn vào từng tọa độ cell.

### Tilemap không tự biết thứ gì là “tường”

Việc vẽ một sprite lên Tilemap chỉ tạo **hình ảnh**. Để chặn nhân vật, phải tạo collider cho tilemap/tile và đảm bảo Physics2D layer collision được bật. Ngược lại, nếu vô tình thêm TilemapCollider2D lên GroundTilemap, Player có thể bị chặn trên **mọi ô sàn** và không di chuyển được.

## 4. Vật lý 2D: TilemapCollider2D và CompositeCollider2D

Chọn `WallsTilemap`:

1. Thêm **TilemapCollider2D**. Trong Tile asset/sprite, dùng Collider Type phù hợp (ví dụ Grid hoặc Sprite); kiểm tra tile có hình collider mong muốn. Không phải tile đồ họa nào cũng mặc định có collider hữu ích.
2. Thêm **Rigidbody2D** và đặt **Body Type = Static** nếu muốn ghép hình vật lý tĩnh theo workflow tilemap.
3. Thêm **CompositeCollider2D** và cấu hình `TilemapCollider2D` tham gia composite. Ở Unity cũ có ô **Used By Composite**; Unity mới có lựa chọn **Composite Operation** như Merge. Tên Inspector khác nhau theo version; mục tiêu là collider tilemap do CompositeCollider2D xử lý.
4. Chọn **Geometry Type = Polygons** hoặc hình học phù hợp để gộp các cạnh ô kề nhau; test thật bằng Gizmos và chạy Player. Composite chỉ là tối ưu/định hình collision, không phải bắt buộc để một ô đơn chặn được Player.
5. Tạo Physics Layer `Player` và `Solid`, bật cặp **Player ↔ Solid** trong **Project Settings → Physics 2D → Layer Collision Matrix**.
6. Chọn Collider2D của tường **Is Trigger = false**; nếu bật trigger, Player nhận callback nhưng không bị vật lý chặn.

**Vì sao gộp collider?** Nếu hàng trăm tile mỗi ô có cạnh độc lập, physics broadphase/narrowphase và tiếp xúc có thể phức tạp hơn cần thiết. CompositeCollider2D tạo hình gộp cho vùng tĩnh và thường làm va chạm mượt hơn tại đường nối các ô. Tuy nhiên đừng áp dụng một cấu hình “gộp tất cả” mù quáng: cửa mở đóng, tường động và những tile khác kiểu collider có thể cần nhóm riêng.

### Thiết lập Player Rigidbody2D/Collider2D

| Thành phần | Giá trị lab | Lý do |
| --- | --- | --- |
| `Rigidbody2D.Body Type` | **Dynamic**. | Được physics giải quyết va chạm với tường tĩnh. |
| `Rigidbody2D.Gravity Scale` | **0**. | Top-down XY, không bị kéo xuống trục Y như platformer. |
| `Rigidbody2D.Freeze Rotation Z` | **Bật**. | Va tường không làm sprite xoay như viên bi. |
| `Rigidbody2D.Collision Detection` | **Continuous** nếu cần cho tốc độ/kích thước. | Giảm nguy cơ đi xuyên collider mỏng; vẫn phải kiểm thử. |
| `Rigidbody2D.Interpolation` | **Interpolate** nếu camera follow mượt. | Làm mượt hiển thị giữa các bước physics. |
| `CapsuleCollider2D / CircleCollider2D` | Chọn một collider bao thân, không quá rộng. | Ít vướng góc hơn BoxCollider2D trong hành lang hẹp. |
| `Physics Material 2D` | Friction thấp nếu muốn trượt dọc tường. | Tránh nhân vật dính cạnh; đo và kiểm thử khi cần. |

**Không trộn API 2D và 3D:** `Rigidbody2D` làm việc với `Collider2D`, `OnTriggerEnter2D`, `Physics2D`; không thể mong `OnTriggerEnter(Collider)` của vật lý 3D xử lý một `CircleCollider2D`.

**Đơn vị/timing:** `Rigidbody2D` được mô phỏng theo **Fixed Timestep**, thường mặc định 0,02 giây, nhưng phải xem Project Settings thực tế. Đọc input trong `Update` rồi cập nhật chuyển động Rigidbody trong `FixedUpdate` để tránh buộc physics theo FPS render. Không dùng `transform.position += ...` song song với Rigidbody khi đang muốn nó giải quyết collision.

## 5. Tạo Input Actions cho bàn phím và gamepad

Trong `Assets/Input`, tạo một **Input Actions asset** ví dụ `CrystalControls.inputactions`. Trong asset:

- **Action Map:** `Gameplay`.
- **Action:** `Move`, **Action Type = Value**, **Control Type = Vector2**.
- **Keyboard:** thêm **2D Vector Composite** với Up=W, Down=S, Left=A, Right=D; có thể tạo composite thứ hai cho phím mũi tên.
- **Gamepad:** binding `<Gamepad>/leftStick`.
- Không dùng Input Action `Button` cho Move vì code đọc `Vector2`.
- Chọn **Input System xử lý event ở Dynamic Update** (nếu workflow đang dùng) để mã đọc `Move` trong `Update` và áp dụng vật lý trong `FixedUpdate`.

Ví dụ màn cấu hình:

```text
CrystalControls.inputactions
└── Gameplay (Action Map)
    └── Move [Value, Vector2]
        ├── 2D Vector (WASD)
        │   ├── Up      <Keyboard>/w
        │   ├── Down    <Keyboard>/s
        │   ├── Left    <Keyboard>/a
        │   └── Right   <Keyboard>/d
        ├── 2D Vector (arrows)
        │   ├── Up      <Keyboard>/upArrow
        │   ├── Down    <Keyboard>/downArrow
        │   ├── Left    <Keyboard>/leftArrow
        │   └── Right   <Keyboard>/rightArrow
        └──             <Gamepad>/leftStick
```

**Input System lưu logic input tách khỏi code gameplay:** muốn hỗ trợ joystick ảo trên mobile sau này có thể thêm binding/control scheme phù hợp mà không cần viết lại thuật toán vật lý. Tuy nhiên UI touch/virtual joystick vẫn cần triển khai và test riêng; **desktop Move binding không tự tạo màn hình cảm ứng**.

**Quan trọng:** lớp di chuyển ở mục sau nhận `InputActionReference` trỏ đúng action `Gameplay/Move`. Mẫu cho một Player và **sở hữu duy nhất** action đó; khi `OnEnable` nó bật action, khi `OnDisable` nó tắt. Nếu nhiều component cùng dùng/chia sẻ action, không tùy tiện Disable từ một component; nên quản lý enable/disable ở `PlayerInput` hoặc chủ sở hữu InputActionMap trung tâm.

## 6. C# — PlayerMover2D đọc input và di chuyển bằng Rigidbody2D

Tạo `PlayerMover2D.cs`. Trong Inspector, kéo **Input Action Reference = CrystalControls/Gameplay/Move**, gắn Rigidbody2D lên cùng GameObject và đặt **Move Speed = 4**:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(Rigidbody2D))]
public sealed class PlayerMover2D : MonoBehaviour
{
    [SerializeField] private InputActionReference moveAction;
    [SerializeField, Min(0.1f)] private float moveSpeed = 4f;

    private Rigidbody2D body;
    private Vector2 input;
    private Vector2 spawnPosition;
    private bool movementEnabled = true;

    private void Awake()
    {
        body = GetComponent<Rigidbody2D>();
        spawnPosition = body.position;
    }

    private void OnEnable()
    {
        // Trong prototype, chỉ component này sở hữu Move action.
        if (moveAction != null && moveAction.action != null)
            moveAction.action.Enable();
    }

    private void Update()
    {
        if (!movementEnabled ||
            moveAction == null || moveAction.action == null)
        {
            input = Vector2.zero;
            return;
        }

        // Chặn lợi thế tốc độ đi chéo và stick magnitude > 1.
        input = Vector2.ClampMagnitude(
            moveAction.action.ReadValue<Vector2>(), 1f);
    }

    private void FixedUpdate()
    {
        // Chỉ một nơi ghi vận tốc cho cùng Rigidbody2D.
        WriteVelocity(movementEnabled
            ? input * moveSpeed : Vector2.zero);
    }

    public void Respawn()
    {
        // Dịch chuyển tại điểm spawn đã ghi lúc Awake.
        input = Vector2.zero;
        body.position = spawnPosition;
        body.rotation = 0f;
        WriteVelocity(Vector2.zero);
        body.angularVelocity = 0f;
        body.WakeUp();
    }

    public void StopMovement()
    {
        movementEnabled = false;
        input = Vector2.zero;
        WriteVelocity(Vector2.zero);
    }

    private void OnDisable()
    {
        input = Vector2.zero;
        if (body != null)
            WriteVelocity(Vector2.zero);

        if (moveAction != null && moveAction.action != null)
            moveAction.action.Disable();
    }

    private void WriteVelocity(Vector2 value)
    {
#if UNITY_6000_0_OR_NEWER
        body.linearVelocity = value;
#else
        body.velocity = value;
#endif
    }
}
```

**Tách hai nhịp:**

- `Update` đọc **ý định di chuyển** từ Input System. Không tự di chuyển Transform tại đây.
- `FixedUpdate` ghi vận tốc của Rigidbody2D để Unity giải va chạm tường ở timestep vật lý.
- `OnDisable` ngắt action **vì prototype có đúng một chủ sở hữu**. Nếu ứng dụng có nhiều người chơi/map dùng chung asset, tổ chức input ownership lại trước khi tái sử dụng mã.
- `Respawn` đặt lại vị trí và vận tốc, ngăn nhân vật tiếp tục trượt sau khi bị bẫy. Bài không có teleport trong mỗi frame; đây là hành động hiếm khi nhận sát thương.
- `StopMovement` khóa đầu vào khi thắng/thua và xóa vận tốc; không cần thay `Time.timeScale` nên UI Button vẫn có thể hoạt động.

**Vì sao không dùng `transform.Translate`?** Khi GameObject có Dynamic Rigidbody2D, cập nhật Transform trực tiếp mỗi frame có thể bỏ qua/gián đoạn bước giải va chạm. Với bài top-down có tường, đặt velocity hoặc dùng `Rigidbody2D.MovePosition` trong `FixedUpdate` theo mô hình chuyển động được chọn sẽ nhất quán hơn. Hai cách có trade-off khác nhau; **đừng dùng cả hai đồng thời**.

### Chuyển động theo FPS và tốc độ

Khi dùng vận tốc **4 units/giây**, nếu Physics chạy 50 lần/giây (`fixedDeltaTime = 0,02 s`), quãng dịch chuyển lý tưởng trên mỗi bước khi không va chạm là:

\[
\Delta s = v\Delta t = 4\ \text{units/s}\times0{,}02\ \text{s}
= 0{,}08\ \text{units}.
\]

Đây là phép tính đơn giản khi vận tốc không đổi, không phải lời hứa nhân vật luôn dịch chính xác 0,08 units do collider/contact có thể chặn. **Không nhân thêm `Time.fixedDeltaTime` vào giá trị velocity**: velocity đã tính theo units/giây; nhân vào lần nữa sẽ khiến tốc độ phụ thuộc timestep.

### Kiểm thử nhanh trước khi thêm gameplay

Đặt một tường dài trên WallsTilemap, nhấn Play:

1. W/A/S/D và mũi tên/gamepad di chuyển đúng chiều.
2. Đi chéo không nhanh hơn so với đi thẳng quá mức do chuẩn hóa vector.
3. Nhân vật bị tường chặn và trượt dọc cạnh nếu Physics Material/Collider cho phép.
4. Thả phím thì velocity về 0; không bị một script khác ghi chồng.
5. Nếu input không phản hồi: kiểm tra package Input System, Active Input Handling, action reference, `Action Type=Value`, đúng binding và component có được Enable không.

## 7. C# — thu thập tinh thể, bộ đếm và prefab Trigger

Tách **logic đếm thuần C#** khỏi component Unity để dễ unit test. Tạo `GemCounter.cs`:

```csharp
using System;

public sealed class GemCounter
{
    public int Required { get; }
    public int Collected { get; private set; }
    public bool IsComplete => Collected >= Required;

    public GemCounter(int required)
    {
        if (required <= 0)
            throw new ArgumentOutOfRangeException(nameof(required));

        Required = required;
    }

    public bool TryAdd()
    {
        if (IsComplete)
            return false;

        Collected++;
        return true;
    }
}
```

Tiếp theo, tạo `PlayerInventory.cs` gắn trên **cùng GameObject** với Player Collider2D:

```csharp
using System;
using UnityEngine;

public sealed class PlayerInventory : MonoBehaviour
{
    [SerializeField, Min(1)] private int requiredGems = 3;

    private GemCounter counter;
    public event Action<int, int> Changed;

    public int Collected => counter?.Collected ?? 0;
    public int Required => counter?.Required ?? Mathf.Max(1, requiredGems);
    public bool HasAllGems => counter != null && counter.IsComplete;

    private void Awake()
    {
        counter = new GemCounter(Mathf.Max(1, requiredGems));
    }

    public bool TryCollect()
    {
        if (!counter.TryAdd())
            return false;

        Changed?.Invoke(counter.Collected, counter.Required);
        return true;
    }
}
```

Cuối cùng, tạo `CrystalPickup.cs` trên **prefab Crystal** có **CircleCollider2D → Is Trigger = true**:

```csharp
using UnityEngine;

[RequireComponent(typeof(Collider2D))]
public sealed class CrystalPickup : MonoBehaviour
{
    private bool collected;

    private void OnTriggerEnter2D(Collider2D other)
    {
        if (collected ||
            !other.TryGetComponent<PlayerInventory>(out var inventory))
            return;

        if (!inventory.TryCollect())
            return;

        collected = true;
        GetComponent<Collider2D>().enabled = false;
        Destroy(gameObject);
    }
}
```

### Tại sao dùng TryCollect?

- `GemCounter` đặt **Required = 3** và không cho tăng vượt quá 3, giúp dễ test bài toán có đúng ba tinh thể.
- Trigger có thể được gọi nhiều lần trong các tình huống collider/physics phức tạp; cờ `collected` và tắt Collider ngăn nhận lặp khi đã xử lý.
- Chỉ `Destroy` khi inventory thực sự nhận tinh thể; một Crystal thứ tư được tạo nhầm sẽ **không biến mất** nếu bộ đếm đã đầy, nhờ đó lộ lỗi thiết kế level thay vì âm thầm che nó.
- Mẫu giả định Player có Collider2D và `PlayerInventory` **trên cùng GameObject**. Nếu nhân vật dùng nhiều child colliders, dùng `other.attachedRigidbody?.GetComponent<PlayerInventory>()` hoặc giao diện nhận tương tác từ root, chứ không dựa vào `TryGetComponent` trên child.
- Không dùng `OnCollisionEnter2D` cho Crystal vì collider được đặt **Is Trigger**. Crystal không ngăn đường đi.

### Gắn prefab trong Inspector

1. Tạo một Sprite/Placeholder hình thoi cho Crystal, gắn CircleCollider2D Is Trigger.
2. Thêm `CrystalPickup`, đưa GameObject thành prefab `Crystal.prefab`.
3. Đặt ba instance vào **tâm các ô (3,3), (12,3), (8,8)**. Không đặt Crystal lên ô WallsTilemap.
4. Chọn Collider2D và Layer Collision Matrix sao cho **Player ↔ Pickup trigger** được phép.
5. Nhấn Play, chạm cả ba: bộ đếm lần lượt **1/3, 2/3, 3/3**; một Crystal đã nhặt không xuất hiện lại cho tới khi restart scene.

**Không yêu cầu mọi vật phẩm dùng mô hình số nguyên:** khi phát triển thành game thật, inventory nên có item ID, loại vật phẩm, dữ liệu lưu/khôi phục và UI. Ở prototype một scene, bộ đếm đơn giản là đủ để kiểm chứng đường **collision → state → UI/exit**.

## 8. C# — bẫy, 3 máu và respawn an toàn

Một hazard nằm gần ô **(7,6)** làm mất **1 HP** khi Player chạm vùng Trigger. Nếu nhân vật còn máu, đưa họ về spawn ban đầu, xóa velocity và cho **0,8 giây miễn sát thương** để không lập tức mất máu lần nữa. Nếu hết máu, kết thúc màn ở trạng thái **Thua**.

Tạo `PlayerHealth2D.cs` trên Player; gán `PlayerMover2D` và `LevelSession2D` trong Inspector:

```csharp
using System;
using UnityEngine;

public sealed class PlayerHealth2D : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 3;
    [SerializeField, Min(0f)] private float invulnerableSeconds = 0.8f;
    [SerializeField] private PlayerMover2D mover;
    [SerializeField] private LevelSession2D session;

    private float nextAllowedDamageTime;
    public int CurrentHealth { get; private set; }
    public int MaxHealth => Mathf.Max(1, maxHealth);
    public event Action<int, int> Changed;

    private void Awake()
    {
        CurrentHealth = MaxHealth;
    }

    public void TakeHit()
    {
        if (CurrentHealth <= 0 ||
            session == null ||
            session.Result != LevelResult.Running ||
            Time.time < nextAllowedDamageTime)
            return;

        CurrentHealth--;
        nextAllowedDamageTime = Time.time + invulnerableSeconds;
        Changed?.Invoke(CurrentHealth, MaxHealth);

        if (CurrentHealth == 0)
            session.Lose();
        else
            mover.Respawn();
    }
}
```

Tạo `Hazard2D.cs` trên prefab `Hazard` có **Collider2D Is Trigger = true**:

```csharp
using UnityEngine;

[RequireComponent(typeof(Collider2D))]
public sealed class Hazard2D : MonoBehaviour
{
    private void OnTriggerEnter2D(Collider2D other)
    {
        if (other.TryGetComponent<PlayerHealth2D>(out var health))
            health.TakeHit();
    }
}
```

**Bất biến của respawn:**

| Trạng thái trước chạm bẫy | Sau chạm | Kết quả |
| --- | --- | --- |
| 3 HP, đang chạy | 2 HP, về spawn; velocity = 0. | Tiếp tục chơi. |
| 2 HP, vừa mới respawn và chưa đủ 0,8 s | Vẫn 2 HP. | Không chịu hai hit ngay lập tức. |
| 2 HP, đã hết thời gian miễn sát thương | 1 HP, respawn. | Tiếp tục chơi. |
| 1 HP, tiếp tục chạm bẫy khi đã đủ thời gian | 0 HP, trạng thái Thua. | Dừng di chuyển, hiện UI kết quả. |
| 0 HP hoặc màn đã kết thúc | Không thay đổi. | Không trừ HP âm hay phát kết quả lặp. |

**Điểm cần thận trọng:** thời gian miễn sát thương dùng `Time.time`, là thời gian trò chơi chịu ảnh hưởng `timeScale`; bài **không pause bằng `Time.timeScale = 0`** nên phù hợp. Nếu có pause và muốn miễn sát thương theo thời gian thực, phải thiết kế lại bằng `Time.unscaledTime` hoặc cơ chế tương ứng.

**Không reset số tinh thể khi bị bẫy** trong lab: người chơi chỉ mất máu và quay về spawn, giữ tiến trình nhặt đồ. Đây là quyết định thiết kế có chủ đích. Nếu game muốn mất tinh thể khi chết, phải đổi contract `PlayerInventory` và cập nhật UI/tests cùng lúc.

### Gắn Hazard đúng

1. Dùng một Sprite cảnh báo khác màu sàn, ví dụ vùng dung nham nhỏ; thêm CircleCollider2D/BoxCollider2D và **Is Trigger = true**.
2. Đặt prefab ở vị trí có thể tới được nhưng không chặn đường chính; nếu muốn vùng sát thương dạng Tilemap, dùng một Tilemap/Collider trigger riêng hoặc một hệ kiểm tra ô nguy hiểm có cùng contract.
3. Kiểm tra **Player ↔ Hazard** trong Physics 2D collision matrix và đảm bảo Rigidbody2D thuộc Player.
4. Nhấn Play, chủ động chạm bẫy và xem HP. Không dùng `OnTriggerStay2D` trừ khi có cơ chế tick damage riêng, vì nó có thể trừ rất nhanh qua nhiều physics ticks.

## 9. C# — cửa thoát, trạng thái thắng/thua và chơi lại

Cửa thoát không nên tự quyết toàn bộ vòng đời scene. Một `LevelSession2D` giữ trạng thái **Running / Won / Lost**, khóa di chuyển khi kết thúc và điều khiển các panel kết quả:

```csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public enum LevelResult
{
    Running,
    Won,
    Lost
}

public sealed class LevelSession2D : MonoBehaviour
{
    [SerializeField] private PlayerMover2D mover;
    [SerializeField] private GameObject winPanel;
    [SerializeField] private GameObject losePanel;

    public LevelResult Result { get; private set; } = LevelResult.Running;

    private void Awake()
    {
        Result = LevelResult.Running;
        if (winPanel != null) winPanel.SetActive(false);
        if (losePanel != null) losePanel.SetActive(false);
    }

    public void Win() => Finish(LevelResult.Won);
    public void Lose() => Finish(LevelResult.Lost);

    private void Finish(LevelResult outcome)
    {
        // Chỉ lần kết thúc đầu tiên được chấp nhận.
        if (Result != LevelResult.Running)
            return;

        Result = outcome;
        mover.StopMovement();

        if (winPanel != null)
            winPanel.SetActive(outcome == LevelResult.Won);
        if (losePanel != null)
            losePanel.SetActive(outcome == LevelResult.Lost);
    }

    public void RestartLevel()
    {
        // Scene cần nằm trong Build Settings/Build Profiles.
        Scene scene = SceneManager.GetActiveScene();
        SceneManager.LoadScene(scene.buildIndex);
    }
}
```

Tạo `ExitPortal2D.cs`, gắn trên prefab cửa thoát có **Collider2D Is Trigger = true**:

```csharp
using UnityEngine;

[RequireComponent(typeof(Collider2D))]
public sealed class ExitPortal2D : MonoBehaviour
{
    [SerializeField] private LevelSession2D session;

    private void OnTriggerEnter2D(Collider2D other)
    {
        if (session == null ||
            session.Result != LevelResult.Running ||
            !other.TryGetComponent<PlayerInventory>(out var inventory))
            return;

        if (inventory.HasAllGems)
            session.Win();
        else
            Debug.Log(
                "[EXIT_LOCKED] Collect all crystals before exiting.");
    }
}
```

**Hai đường kết thúc không thể xảy ra cùng lúc:** `Finish` chỉ xử lý khi `Result == Running`. Một trigger có thể báo lặp trong trường hợp player/level bị tái kích hoạt; guard này ngăn một episode thắng bị đổi thành thua hoặc ngược lại.

**Lưu ý trải nghiệm:** trong prototype, đi vào cửa khi thiếu tinh thể chỉ ghi một dòng Console. Để game dễ hiểu hơn, UI có thể hiển thị “Còn 2 tinh thể” trong một label ngắn, hoặc cửa dùng sprite “đang khóa”. Không nên dựa vào việc người chơi mở Console để biết nhiệm vụ.

### Hai kịch bản bắt buộc

1. **Đi thẳng đến Exit trước:** `Collected = 0`; giữ trạng thái Running, không hiện WinPanel. Sau đó đi nhặt đủ tinh thể và trở lại Exit thì thắng.
2. **Mất đủ 3 HP:** `LevelSession2D.Lose()` chạy một lần, khóa di chuyển, hiện LosePanel; nhấn Button **Chơi lại** làm `SceneManager.LoadScene` và phục hồi ba tinh thể, 3 HP, cửa đóng.

**Không đặt `Time.timeScale = 0` khi thắng/thua trong code mẫu**: thao tác restart không phải xử lý khôi phục timeScale. Nếu sau này thêm pause bằng timeScale, bắt buộc đưa nó về 1 trước khi reload hoặc có session manager quản lý thời gian rõ ràng.

## 10. C# — HUD đồng bộ bằng event và camera bám Player

Tạo **Canvas → Screen Space - Overlay**, thêm hai label TextMeshPro (**Crystals: 0/3** và **HP: 3/3**), hai panel kết quả (**Thắng**, **Thua**) và mỗi panel có một Button **Chơi lại**. Nếu package TextMeshPro chưa có, cài/generate TMP essentials theo hướng dẫn của Unity version.

Không cập nhật HUD bằng `GameObject.Find` hoặc gọi `GetComponent` mỗi frame. Dùng event khi số tinh thể/HP thay đổi; đồng thời đồng bộ một lần trong `Start` để tránh trường hợp HUD được bật trước/sau Player `Awake`:

```csharp
using TMPro;
using UnityEngine;

public sealed class CrystalHud : MonoBehaviour
{
    [SerializeField] private PlayerInventory inventory;
    [SerializeField] private PlayerHealth2D health;
    [SerializeField] private TMP_Text crystalsLabel;
    [SerializeField] private TMP_Text healthLabel;

    private void OnEnable()
    {
        if (inventory != null)
            inventory.Changed += RefreshCrystals;
        if (health != null)
            health.Changed += RefreshHealth;
    }

    private void Start()
    {
        // Sau khi các Awake của scene đã khởi tạo state.
        if (inventory != null)
            RefreshCrystals(inventory.Collected, inventory.Required);
        if (health != null)
            RefreshHealth(health.CurrentHealth, health.MaxHealth);
    }

    private void OnDisable()
    {
        if (inventory != null)
            inventory.Changed -= RefreshCrystals;
        if (health != null)
            health.Changed -= RefreshHealth;
    }

    private void RefreshCrystals(int collected, int required)
    {
        if (crystalsLabel != null)
            crystalsLabel.text = $"Crystals: {collected}/{required}";
    }

    private void RefreshHealth(int current, int maximum)
    {
        if (healthLabel != null)
            healthLabel.text = $"HP: {current}/{maximum}";
    }
}
```

Để Camera theo Player mượt mà, có thể dùng **Cinemachine** nếu package đã có, hoặc một script đơn giản sau. Camera chuyển vị trí trong **LateUpdate**, sau khi các bước chuyển động của frame được xử lý:

```csharp
using UnityEngine;

public sealed class CameraFollow2D : MonoBehaviour
{
    [SerializeField] private Transform player;
    [SerializeField, Min(0.1f)] private float followSharpness = 8f;

    private void LateUpdate()
    {
        if (player == null)
            return;

        Vector3 current = transform.position;
        Vector3 target = new Vector3(
            player.position.x,
            player.position.y,
            current.z);

        // Hệ số làm mượt ít phụ thuộc render frame rate.
        float alpha = 1f - Mathf.Exp(
            -followSharpness * Time.deltaTime);
        transform.position = Vector3.Lerp(
            current, target, alpha);
    }
}
```

### Ba chú ý khi nối giao diện

- **Panel thắng/thua:** trong `LevelSession2D` kéo đúng `winPanel`, `losePanel` và `mover`; hai panel ban đầu tắt bởi `Awake`. Button `OnClick` gọi **`LevelSession2D.RestartLevel`**. Scene phải được liệt kê trong build; tránh dùng một scene index không tồn tại.
- **Canvas raycasts:** Button cần EventSystem/Input System UI module phù hợp, nhất là khi project đã bật Input System mới. Một nút trông đúng nhưng không click được thường do EventSystem hoặc canvas raycast, không phải `SceneManager`.
- **Camera bounds:** script trên **không giới hạn camera ở mép map**; với bản đồ 16×12 có thể nhìn thấy vùng ngoài. Ở bước hoàn thiện, thêm camera bounds/Cinemachine Confiner hoặc background phủ rộng hơn, rồi test các aspect ratio. Đừng tự kết luận camera đúng chỉ từ Game view 16:9.

**UI và gameplay tách trách nhiệm:** `CrystalHud` chỉ đọc state và phản hồi event; `PlayerInventory`/`PlayerHealth2D` không nên biết tên GameObject UI. Sau này khi chuyển HUD sang một framework khác, logic nhặt vật phẩm và vật lý không phải viết lại.

## 11. Nối scene, prefab và các lớp va chạm thành một hệ thống

Tới đây đã có các component cần thiết, nhưng Unity **không tự điền mọi serialized reference**. Một script compile thành công không có nghĩa scene đã chạy đúng. Hoàn thiện bằng cách nối từng GameObject trong Inspector và xem các quan hệ:

```mermaid
flowchart LR
    IN["Input Action: Gameplay/Move"] --> M["PlayerMover2D"]
    M --> RB["Player Rigidbody2D"]
    WT["Walls Tilemap + Collider2D"] --> RB
    CR["Crystal Trigger"] --> PI["PlayerInventory"]
    PI --> GC["GemCounter 0..3"]
    PI --> HUD["CrystalHud"]
    HZ["Hazard Trigger"] --> HP["PlayerHealth2D"]
    HP --> M
    HP --> HUD
    HP --> SES["LevelSession2D"]
    EX["Exit Trigger"] --> PI
    EX --> SES
    SES --> M
    SES --> UI["Win/Lose panels + Restart"]
```

### Checklist tham chiếu trong Inspector

| GameObject | Component và tham chiếu phải có | Điều kiện kiểm thử |
| --- | --- | --- |
| **Grid/WallsTilemap** | Tilemap, TilemapRenderer, TilemapCollider2D, Static Rigidbody2D và Composite nếu dùng. | Người chơi không xuyên tường, sàn vẫn đi được. |
| **Player** | SpriteRenderer, Collider2D không trigger, Dynamic Rigidbody2D, `PlayerMover2D`, `PlayerInventory`, `PlayerHealth2D`. | Move X/Y, không ngã xoay, 3 HP, 0/3 crystals. |
| **PlayerMover2D** | `moveAction=Gameplay/Move`, Move Speed=4. | WASD/mũi tên/gamepad, diagonal chuẩn hóa. |
| **PlayerHealth2D** | `mover=Player`, `session=LevelSession`, maxHealth=3, invulnerability=0,8. | Mất máu, respawn an toàn, thua sau 3 hit hợp lệ. |
| **Crystal_01..03** | Prefab Crystal, `CrystalPickup`, Trigger Collider2D. | Mỗi tinh thể chỉ tăng 1 lần. |
| **Hazard** | `Hazard2D`, Trigger Collider2D, visual cảnh báo. | Chỉ tác động khi Player vào trigger. |
| **Exit** | `ExitPortal2D`, `session=LevelSession`, Trigger Collider2D. | Khóa trước 3/3, thắng sau 3/3. |
| **LevelSession** | `LevelSession2D` tham chiếu `PlayerMover2D`, WinPanel/LosePanel. | Tắt Move, hiện đúng panel, Restart. |
| **Canvas/HUD** | `CrystalHud`, reference `inventory`/`health` và hai TMP labels, EventSystem. | Đồng bộ cả khi enable sau khi state đã thay đổi. |
| **Camera** | Orthographic, `CameraFollow2D.player=Player`. | Không đảo trục hay mất Player khỏi khung hình. |

### Layer Collision Matrix tối thiểu

Tạo layers `Player`, `Solid`, `Pickup`, `Hazard`, `Exit` nếu dự án chưa có phân lớp phù hợp:

| Cặp layer | Tương tác trong lab | Loại |
| --- | --- | --- |
| Player ↔ Solid | **Bật** | Collider2D vật lý chặn đường. |
| Player ↔ Pickup | **Bật** | Trigger thu tinh thể. |
| Player ↔ Hazard | **Bật** | Trigger trừ HP. |
| Player ↔ Exit | **Bật** | Trigger điều kiện thắng. |
| Pickup ↔ Hazard/Exit | Không bắt buộc | Không cần tính toán va chạm. |
| Ground ↔ Player | Không cần collider | Sàn chỉ hiển thị, không có lực trọng trường theo Y. |

**Phân biệt layer với sorting layer:** Physics Layer Collision Matrix quyết định Collider2D có tương tác không; **Sorting Layer/Order in Layer** quyết định sprite nào được vẽ trước/sau. Bật sorting cho Player không giúp Player va chạm với tường, và tạo một GameObject layer “Wall” không tự sinh Collider2D.

### Thứ tự đối tượng và trạng thái ban đầu

Lúc scene mở, `PlayerMover2D.Awake` ghi nhận spawn từ Rigidbody2D đang ở cell (2,2), `PlayerInventory.Awake` tạo bộ đếm 0/3, `PlayerHealth2D.Awake` đặt 3 HP, `LevelSession2D.Awake` ẩn panel. `CrystalHud.Start` cập nhật label sau khi các đối tượng đã Awake. Đây là lý do **phải đặt Player đúng điểm spawn trong Scene** trước khi Play; nếu đặt Player thủ công ở một ô tường rồi mong `Respawn` tự biết ô (2,2), code sẽ ghi lại vị trí sai.

Để kiểm tra scene với phiên bản Unity khác, đừng suy từ thứ tự các script trong Hierarchy rằng mọi `Awake/OnEnable` của các object luôn được gọi theo thứ tự mong muốn. Mẫu tổ chức state ở `Awake` và HUD sync trong `Start` để tránh phụ thuộc thứ tự giữa hai GameObject.

## 12. Kiểm thử từ logic thuần C# đến tương tác Unity

Không chỉ chạy một lần tới cửa rồi coi prototype hoàn thành. Chia test thành **EditMode (logic không cần physics)**, **PlayMode (Collider2D/scene/input/UI)** và **Player (đóng gói, platform, hiệu năng)**.

### EditMode: kiểm tra GemCounter bằng NUnit

Để Test Assembly dễ tham chiếu runtime code, trong project lab có thể tạo `CrystalIsland.Runtime.asmdef` dưới `Assets/Scripts`, và `CrystalIsland.Tests.EditMode.asmdef` dưới `Assets/Tests/EditMode` với **Test Assemblies** được bật và tham chiếu runtime assembly. Nếu dùng Input System/TextMeshPro trong runtime asmdef, thêm assembly references tương ứng (ví dụ `Unity.InputSystem`, `Unity.TextMeshPro`) theo Unity version của project. Không giả định một test asmdef tự tham chiếu code nằm trong `Assembly-CSharp` mà không có cấu hình phù hợp.

Tạo `GemCounterTests.cs`:

```csharp
using System;
using NUnit.Framework;

public sealed class GemCounterTests
{
    [Test]
    public void StartsEmptyAndRequiresThree()
    {
        var counter = new GemCounter(3);
        Assert.AreEqual(0, counter.Collected);
        Assert.AreEqual(3, counter.Required);
        Assert.IsFalse(counter.IsComplete);
    }

    [Test]
    public void ThreeCollectionsUnlockButFourthDoesNotIncrement()
    {
        var counter = new GemCounter(3);
        Assert.IsTrue(counter.TryAdd());
        Assert.IsTrue(counter.TryAdd());
        Assert.IsTrue(counter.TryAdd());

        Assert.IsTrue(counter.IsComplete);
        Assert.AreEqual(3, counter.Collected);
        Assert.IsFalse(counter.TryAdd());
        Assert.AreEqual(3, counter.Collected);
    }

    [Test]
    public void InvalidRequiredCountThrows()
    {
        Assert.Throws<ArgumentOutOfRangeException>(
            () => new GemCounter(0));
    }
}
```

Những test này chạy nhanh và giúp chứng minh đếm đúng; **chúng không chứng minh Unity trigger đã hoạt động**. Một prefab bị quên Collider2D vẫn có thể khiến mọi unit test PASS. Vì thế cần kiểm thử nhiều lớp.

### PlayMode: ma trận hành vi theo trạng thái

| Test ID | Thao tác | Kết quả mong đợi | Cần quan sát |
| --- | --- | --- | --- |
| **P01** | Chạy thẳng vào tường từ nhiều góc. | Không xuyên tường, không bị kéo xuống Y. | Player position và collider, Physics2D. |
| **P02** | Di chuyển chéo cùng thời gian với đi thẳng. | Không vượt quá tốc độ Move Speed đã đặt. | Quãng đường/thời gian cùng điều kiện. |
| **P03** | Nhặt Crystal_01 hai lần nếu cố quay lại. | Chỉ cộng một lần; prefab bị hủy. | HUD 1/3, scene không còn Crystal_01. |
| **P04** | Đi vào Exit khi Collected = 0,1 hoặc 2. | Không thắng; vẫn điều khiển được. | `LevelSession.Result == Running`. |
| **P05** | Nhặt đủ 3 rồi vào Exit. | WinPanel hiện, Move dừng. | HUD 3/3, Result Won. |
| **P06** | Chạm Hazard khi đang di chuyển. | HP giảm 1, Player về spawn, velocity bằng 0. | Transform/Rigidbody và HUD. |
| **P07** | Chạm bẫy ngay sau respawn, chưa hết 0,8 s. | Không mất thêm HP. | HP và thời điểm va chạm. |
| **P08** | Nhận đủ ba hit hợp lệ. | LosePanel hiện, Move dừng; HP không âm. | Result Lost. |
| **P09** | Nhấn Chơi lại sau Thắng và Thua. | Scene khởi động mới; 0/3, 3 HP, panels ẩn. | Scene và state mới. |
| **P10** | Thử gamepad rồi ngắt kết nối. | Input xử lý phù hợp, không giữ di chuyển mãi. | Input action và velocity. |
| **P11** | Thử ở độ phân giải/aspect ratio khác. | Camera/HUD vẫn đọc được; Button click được. | Game view và Player. |

**Cách tự động hóa dần:** bắt đầu bằng unit test `GemCounter` và manual PlayMode checklist, sau đó dùng Unity Test Framework/`UnityTest` tạo scene fixture và mô phỏng trigger/di chuyển qua các bước `FixedUpdate`. Nếu dự án dùng Input System test fixture, gửi input qua thiết bị test ảo thay vì phụ thuộc bàn phím thật. **Không coi việc gọi trực tiếp `OnTriggerEnter2D` thay cho physics là test va chạm đầy đủ**.

### Kiểm thử vật lý có thể lặp lại

Để so kết quả giữa hai lần:

1. Ghi Unity version, Physics 2D timestep, Layer Collision Matrix, Rigidbody2D settings và scene revision.
2. Giữ tốc độ Move=4, cùng wall layout và phương pháp nhập input.
3. Khi đo movement timing, dùng các mốc thời gian mô phỏng/physics, không đo bằng số render frames không đồng nhất.
4. Với camera, nhìn cả **Sprite Renderer interpolation** và vị trí Rigidbody; camera mượt không chứng minh collider đúng.
5. Với trigger/hit, đảm bảo bẫy không chạm spawn và cặp Physics Layers cho phép callback 2D.

### Các phép kiểm âm tính hữu ích

Chủ động gây một sai cấu hình **trên branch lab**, quan sát lỗi, rồi sửa:

- Tắt Player ↔ Solid layer interaction: nhân vật có thể xuyên tường, cho thấy vấn đề nằm ở physics matrix chứ không phải Tile Palette.
- Bật `Is Trigger` trên WallsTilemap: tường hết chặn dù hình ảnh không đổi.
- Đổi action `Move` từ Vector2 thành Button: Input System hoặc wrapper không đọc được vector như thiết kế.
- Gỡ reference `LevelSession2D` khỏi Exit: cửa không báo thắng dù nhặt đủ; cần Inspector validation và cảnh báo cấu hình.
- Tắt EventSystem: Button có thể không nhận click dù logic `RestartLevel` đúng.

Không merge những thay đổi phá cấu hình này vào nhánh chính; mục tiêu là giúp người học **chẩn đoán theo tầng** thay vì sửa một loạt script không liên quan.

## 13. Đóng gói Player và đo hiệu năng 2D trên thiết bị đích

Prototype là một phần của module **phát triển và phát hành Unity**, nên đích cuối không chỉ là cửa sổ Editor. Tạo một **Player build thử nghiệm** và kiểm tra scene/input/asset packaging:

1. Thêm `Assets/Scenes/CrystalIsland.unity` vào **Scenes In Build/Build Profiles** theo Unity version; bật scene và xác minh Build Index hợp lệ.
2. Chọn **build target** phù hợp, ví dụ Windows x86-64; kiểm tra Input System package và TextMeshPro assets/fonts được đóng gói. Đừng chỉ nhìn Game view trong Editor.
3. Xác nhận Player Settings (resolution, window mode, scripting backend, graphics API) phù hợp platform; nếu sau này nhắm Android/iOS, cần **touch controls** hoặc kết nối gamepad thực, không giả định WASD đủ cho mobile.
4. Build Development Player để lấy logs/profiling khi cần, chạy kịch bản P01–P11 trên Player; sau đó thử một **release-like build** để tránh khác biệt do Development settings.
5. Chụp/lưu báo cáo **tính năng, exceptions, frame time, memory, UI aspect ratio và build metadata**. Nếu không có thiết bị target, ghi **Not Tested** chứ không gọi test Editor là Player PASS.

### Ngân sách frame và phần đáng đo

Với mục tiêu 60 FPS, ngân sách trung bình mỗi frame là:

\[
\frac{1000\ \text{ms}}{60}\approx16{,}67\ \text{ms/frame}.
\]

Đây là **ngân sách tổng** (CPU/GPU/synchronization), không phải thời gian được phép dành riêng cho Physics2D. Khi đo, xem **p50/p95/p99 frame time** trên Player để phát hiện spike do tải scene, UI, Tilemap rebuild hoặc GC; FPS trung bình một mình không mô tả được độ mượt.

| Khu vực | Tín hiệu cần xem | Bước cải thiện đầu tiên |
| --- | --- | --- |
| **Physics2D** | Contacts, Collider count, FixedUpdate cost. | WallsTilemap dùng Composite phù hợp; không tạo một Rigidbody động cho mỗi ô tường. |
| **TilemapRenderer** | Batches/draw calls, sorting, sprite material. | Đồng nhất material/atlas khi có thể, giảm layers không cần. |
| **Sprites/Texture** | Texture memory, overdraw, pixels per unit. | Sprite Atlas, texture import/compression theo target, hạn chế ảnh quá lớn. |
| **C# GC Alloc** | Allocations mỗi frame ở `Update`/`FixedUpdate`. | Không tạo danh sách, chuỗi log hoặc `FindObjectOfType` liên tục. |
| **Input System** | Actions enabled, device pairing, event mode. | Chỉ bật action maps cần thiết; không poll lặp trên hàng chục script. |
| **UI** | Canvas rebuild, TextMeshPro label updates. | Event-driven HUD thay vì gán text mỗi frame. |
| **Camera** | Rung/jitter khi Player di chuyển. | Rigidbody Interpolate, camera update đúng pha, kiểm tra bounds. |
| **Loading/Build** | Asset missing, font fallback, shader differences. | Smoke scene trên Player, không chỉ Editor. |

**Phép đo minh họa, không phải kết quả thực:** nếu một Player có p50 9 ms, p95 15 ms và p99 24 ms, không thể chỉ nói “đạt 60 FPS” vì các frame ở đuôi p99 đã vượt 16,67 ms. Khi nhận số đo thật, ghi số frames, thiết bị, độ phân giải, quality settings và kịch bản (đứng yên/di chuyển qua tường/nhặt tinh thể/đổi UI).

**Không tối ưu sớm bằng mọi giá:** với bản đồ 16×12, chi phí thường rất nhỏ; trước tiên cần đúng tính năng và không có crash. Chỉ tăng quy mô tilemap, atlas, collider và tối ưu UI khi Profiler chỉ ra một bottleneck thật hoặc dự án định hỗ trợ thiết bị yếu.

## 14. Bài thực hành: hoàn thành prototype Đảo Thạch Anh

**Tình huống:** nhóm hai người muốn trình bày một bản Unity 2D có thể điều khiển trong buổi review. Người chơi bắt đầu ở góc dưới trái, thu thập ba tinh thể, phải tránh một vùng nguy hiểm và trở về cửa thoát ở góc trên phải. Nhóm chỉ có thời gian làm **một màn chơi hoàn chỉnh**, không cần shop, lưu cloud, multiplayer hoặc inventory nhiều loại vật phẩm.

### Đề bài và dữ kiện

| Nhóm | Yêu cầu |
| --- | --- |
| **Scene** | `CrystalIsland.unity`; camera Orthographic; Canvas có hai label và Win/Lose panels. |
| **Tilemap** | Ground/Decoration/Walls tách riêng; Grid **16×12**, cells 1×1, tường biên có collider. |
| **Player** | Spawn cell **(2,2)**, top-down XY, Dynamic Rigidbody2D, Gravity Scale 0. |
| **Input** | Action `Gameplay/Move` Vector2, WASD/mũi tên và gamepad left stick. |
| **Move speed** | **4 units/s**, không có lợi thế chéo. |
| **Collectibles** | Ba prefab ở **(3,3), (12,3), (8,8)**, mỗi prefab chỉ cộng một lần. |
| **Hazard** | Gần cell **(7,6)**, trừ **1 HP**, respawn, miễn sát thương **0,8 s**. |
| **Exit** | Cell **(13,9)**; thắng khi `Collected == 3`. |
| **Health** | Bắt đầu 3 HP; về 0 thì thua; restart đưa về 3 HP và 0/3. |
| **Test** | NUnit `GemCounterTests`, checklist PlayMode P01–P11 và một Player build. |
| **Bàn giao** | Source Unity có .meta, scene/prefabs, build, ảnh/video màn thắng-thua và test report. |

### Giai đoạn A — dựng level trước khi viết gameplay

1. Tạo project 2D và scene `CrystalIsland`. Cài/kiểm tra Tilemap Editor, Input System, TextMeshPro theo phiên bản Unity đã khóa.
2. Import bộ sprite đơn giản (có thể dùng hình vuông/tròn placeholder), đặt PPU nhất quán, tạo Tile Palette.
3. Tạo Grid, ba Tilemap. Tô sàn trong 16×12 ô; vẽ tường bao quanh theo X=0/15 và Y=0/11; chưa vẽ tường chắn bên trong.
4. Chỉ WallsTilemap có TilemapCollider2D, Static Rigidbody2D, CompositeCollider2D khi phù hợp. GroundTilemap không có collider.
5. Thêm Player Rigidbody2D/Collider2D ở **tâm cell (2,2)**; thêm Camera, chỉnh sorting layer và Game view.
6. Nhấn Play và nhìn trực quan trước khi thêm code: tile không bị sai pivot/PPU, Player không bị sàn che hoặc nằm ngoài camera.

**Điểm kiểm tra A:** map 16×12 hiển thị đúng, tường có Collider Gizmos, không có compiler/import error. Nếu không đạt, **chưa chuyển sang viết gameplay**.

### Giai đoạn B — điều khiển và physics

7. Tạo `CrystalControls.inputactions`, action `Gameplay/Move` với hai composite keyboard và gamepad stick. Bật package trong Active Input Handling nếu cần.
8. Thêm `PlayerMover2D` và gán Input Action Reference. Gắn Rigidbody2D Gravity Scale=0, Freeze Rotation Z, Interpolate nếu cần.
9. Chạy P01/P02: đi quanh sân, ép Player sát tường và thử di chuyển chéo. Nếu xuyên tường, kiểm tra collider/layer trước khi thay input code.
10. Thêm tường nội bộ theo ý muốn, nhưng giữ **ít nhất một lối đi hợp lệ** từ spawn đến cả ba tinh thể và cửa. Ghi lại đường đi dự kiến để reviewer có thể kiểm thử.

**Điểm kiểm tra B:** di chuyển bằng keyboard và gamepad (nếu có gamepad), camera thấy Player, tường chặn thật, không còn velocity khi ngừng.

### Giai đoạn C — tương tác và thắng/thua

11. Thêm `GemCounter`/`PlayerInventory`, tạo Crystal prefab có trigger, đặt tại ba ô đã giao. Dùng PlayMode kiểm tra sau từng lần nhặt bộ đếm tăng đúng 1.
12. Thêm Hazard prefab ở cell (7,6), `PlayerHealth2D` và reference `PlayerMover2D`/`LevelSession2D`. Thử ba lần nhận hit cách nhau hơn 0,8 s.
13. Thêm Exit prefab ở cell (13,9), `ExitPortal2D` và `LevelSession2D`. Thử vào Exit trước khi đủ tinh thể, rồi đủ ba tinh thể mới thắng.
14. Tạo Canvas, TMP labels và hai panel. Gán Win/LosePanel vào Session, `CrystalHud` vào HUD; Button OnClick gọi `RestartLevel`.
15. Dùng PlayMode chạy **một vòng đầy đủ**: 0/3 → 1/3 → chạm bẫy còn 2 HP → 3/3 → Exit → Won → Restart → 0/3 và 3 HP. Chạy thêm vòng thua: đủ ba hit hợp lệ → Lost → Restart.

**Điểm kiểm tra C:** các event, UI và scene state khớp nhau; không cần mở Console mới hiểu đã nhặt bao nhiêu đồ. Nếu một component bị thiếu serialized reference, sửa cấu hình trong Inspector và bổ sung checklist.

### Giai đoạn D — kiểm thử và chuẩn bị bàn giao

16. Tạo runtime/test asmdefs khi cần, chạy `GemCounterTests` trong EditMode. **Yêu cầu 0 failed tests** cho bộ đếm.
17. Điền checklist P01–P11; với ca dùng gamepad hoặc thiết bị chưa có, ghi **Not Tested** kèm lý do thay vì tự nhận PASS.
18. Build desktop Player, chạy lại vòng thắng/thua và kiểm tra HUD/Restart/Tilemap collisions. Nếu Player thiếu font/sprite hoặc input, khắc phục trước khi bàn giao.
19. Mở Profiler trên Player/Development Build theo khả năng, lấy ít nhất frame time p50/p95/p99, GC Alloc và thông tin máy/build. Nếu chưa có số đo thật, để trống và ghi **Not Measured**.
20. Commit scene, scripts, prefabs, tiles và `.meta`. Ghi rõ Unity Editor version, packages (Input System, Tilemap, TextMeshPro nếu dùng), build target và các bước chạy.

### Phiếu nghiệm thu

| Mã | Tiêu chí | Kỳ vọng | Bằng chứng người học điền |
| --- | --- | --- | --- |
| **T01** | Cấu trúc Tilemap | Ground không chặn, Walls chặn; Grid 16×12. | Inspector/Gizmos. |
| **T02** | Input System | Move Vector2 hỗ trợ keyboard và gamepad nếu có. | Video/Play Mode. |
| **T03** | Physics2D | Player không xuyên tường, gravity không kéo xuống. | Thử va chạm nhiều góc. |
| **T04** | Tốc độ chéo | Không chạy nhanh hơn Move Speed thiết kế. | Thời gian/quãng đường. |
| **T05** | Thu thập | Đúng **3 lần** nhận tinh thể, không cộng lặp. | HUD 0/3→3/3, logs/test. |
| **T06** | Exit khóa/mở | Chưa đủ: Running; đủ 3: Won. | Video/Result state. |
| **T07** | Hazard | Mỗi hit hợp lệ trừ 1 HP, respawn/xóa velocity. | HUD/Transform/physics. |
| **T08** | Miễn sát thương | Hit trong 0,8 s không trừ tiếp. | Thử timing theo điều kiện. |
| **T09** | Trạng thái thua | HP = 0 → Lost, dừng Move. | LosePanel. |
| **T10** | Restart | Khôi phục 0/3, 3 HP, 3 Crystal và UI ban đầu. | Chạy cả hai trường hợp thắng/thua. |
| **T11** | EditMode | `GemCounterTests` đều PASS. | Test Runner XML/screenshot. |
| **T12** | Player build | Chạy trọn vòng chơi không exception. | File build + Player log. |
| **T13** | Hiệu năng | Có số đo frame/GC trên target nếu hỗ trợ. | Profiler report hoặc Not Measured. |

**Điều kiện hoàn thành STEP thực hành:** build có **vòng chơi thắng/thua/restart**, ít nhất các ca chức năng bắt buộc đạt, không có Missing Script, player và tilemap không lệch collider, và người khác có thể checkout project chạy theo hướng dẫn. Một video Player đi tới Exit **không đủ** nếu chưa chứng minh va chạm, input, vật phẩm và điều kiện cửa.

### Mở rộng sau khi bản gốc đã ổn

Chọn **một** hạng mục mở rộng rồi đo lại, không thêm tất cả cùng lúc:

- **Âm thanh:** AudioSource + các clip nhặt đồ/va bẫy/thắng; tránh phát AudioClip bị hủy hoặc nhiều clip chồng vô hạn.
- **Animation:** Animator 4 hướng; trộn animation idle/walk theo `Move Vector2` mà không thêm một script khác ghi Rigidbody velocity.
- **Đường đi:** tạo tường nội bộ phức tạp hơn, đặt checkpoints hoặc thêm cửa cần chìa khóa; kiểm tra lại tính khả thi từ spawn.
- **Camera:** sử dụng Cinemachine Confiner/bounds nếu package đã được cấu hình; test màn hình 16:9, 4:3, portrait nếu cần.
- **Lưu kết quả:** ghi thời gian hoàn thành hoặc kỷ lục qua PlayerPrefs **chỉ khi phù hợp**; đừng dùng PlayerPrefs cho dữ liệu nhạy cảm/điểm số cần chống gian lận.
- **Mobile:** thêm On-Screen Controls/virtual joystick của Input System, chỉnh UI scale và kiểm thử touch trên thiết bị.

Những phần này thuộc **bước phát triển tiếp theo**, không phải điều kiện bắt buộc để chứng minh prototype 2D đầu tiên đã tích hợp đúng.

## 15. Lỗi thường gặp và thứ tự chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra đầu tiên |
| --- | --- | --- |
| Nhấn WASD không di chuyển | Chưa enable Input System, sai action reference, binding sai, component bị disable. | `CrystalControls/Gameplay/Move` Value Vector2, OnEnable, PlayerInput/action ownership. |
| Di chuyển chéo nhanh hơn đi thẳng | Không normalize/clamp vector input. | `Vector2.ClampMagnitude(input,1)` và phép đo đơn giản. |
| Nhân vật đi nhanh/chậm bất thường sau đổi timestep | Nhân `fixedDeltaTime` vào velocity hoặc ghi Transform theo render FPS. | `FixedUpdate` và vận tốc units/s trong `PlayerMover2D`. |
| Player đi xuyên WallsTilemap | Chưa có TilemapCollider2D, Trigger bật, layer matrix tắt hoặc Rigidbody/Collider sai loại. | Collider Gizmos và Physics 2D Layer Collision Matrix. |
| Player không thể đi trên Ground | GroundTilemap bị thêm collider khắp sàn hoặc Gravity Scale khác 0. | Inspector Ground/Player Rigidbody2D. |
| Va góc tường bị giật/kẹt | Tile colliders rời, collider Player quá rộng, friction cao. | CompositeCollider2D/Physics Material 2D và collider shape. |
| Sprite nằm lệch tâm ô | Dùng CellToWorld gốc ô, pivot/PPU sai. | `GetCellCenterWorld` và Sprite Editor PPU/pivot. |
| Nhân vật biến mất sau Camera follow | Camera Z sai, Sorting Layer/Order, target reference sai. | Orthographic camera + CameraFollow2D. |
| Crystal nhìn thấy nhưng nhặt không được | Is Trigger tắt, layer collision tắt, PlayerInventory không cùng object Collider. | Trigger 2D callback, Rigidbody2D và reference. |
| Một Crystal cộng nhiều điểm | Nhiều callback/collider hoặc logic không khóa sau nhận. | Cờ `collected`, `TryCollect` và Collider2D disable. |
| HUD luôn 0/3 dù inventory tăng | Chưa gán label hoặc inventory reference, event chưa subscribe. | `CrystalHud` Inspector + Start refresh/Changed event. |
| Hazard giảm cả 3 HP cùng lúc | Dùng `OnTriggerStay2D` không cooldown hoặc nhiều colliders gây hit liên tiếp. | `Time.time < nextAllowedDamageTime` và source va chạm. |
| Bị teleport nhưng vẫn trượt | Chỉ set Transform, chưa xóa Rigidbody2D velocity. | `PlayerMover2D.Respawn` và body velocity. |
| Đã đủ 3 Crystal nhưng không thắng | Exit Is Trigger/layer sai, session reference null hoặc đủ đồ trên inventory khác. | `ExitPortal2D`/`PlayerInventory` và scene refs. |
| Chưa nhặt đủ mà vẫn thắng | Điều kiện so sai hoặc `LevelSession.Win` được gọi từ nơi khác. | `HasAllGems` và call sites của `Win()`. |
| Click Chơi lại không có tác dụng | Không có EventSystem, Button OnClick chưa gắn, Scene không trong build. | Canvas/EventSystem + `RestartLevel` + Scenes In Build. |
| Restart giữ panel thắng nhưng game không chơi được | Scene reload/timeScale/player state chưa reset theo chính sách. | `Awake` của session, Rigidbody/Inventory/Health và timeScale. |
| EditMode tests PASS nhưng Player lỗi | Test chỉ kiểm logic; missing prefab/plugin/scene/input trên Player. | Player log và P01–P11, không suy từ NUnit. |
| Editor mượt, Player giật khi qua tường | Collider count, texture import, GPU, GC hoặc target yếu. | Profiler Physics2D, CPU/GPU frame time và memory trên thiết bị. |
| Build Player thiếu sprite/fonts | Asset references chưa vào scene/build, TMP resources/font fallback lỗi. | Scenes In Build, Sprite/TMP import, Player logs. |

### Quy trình debug theo chiều dữ liệu

Khi một Crystal không được nhặt:

1. **Hình ảnh:** Crystal Sprite có đúng vị trí/tâm ô không?
2. **Vật lý:** Crystal Collider2D Is Trigger, Player Rigidbody2D/Collider2D, Layer Matrix có tương tác không?
3. **Code:** có `OnTriggerEnter2D` không? `other.TryGetComponent<PlayerInventory>` có tìm thấy inventory trên object đang chạm không?
4. **State:** `GemCounter.TryAdd` trả true hay false, count trước/sau bao nhiêu?
5. **UI:** event `Changed` được nhận không, `CrystalHud` có reference TMP label đúng không?

**Chẩn đoán từ tầng gây lỗi trước khi sửa tầng khác.** Nếu Collider không báo trigger, sửa text HUD không làm vật phẩm được nhặt. Nếu inventory tăng nhưng HUD không đổi, sửa TilemapCollider không giúp.

## 16. Tự kiểm tra kiến thức và tổng kết

1. Vì sao bài chọn **Rigidbody2D.gravityScale = 0** thay vì dùng jump/grounded check?
2. GroundTilemap và WallsTilemap khác nhau ở **collider** và **sorting** thế nào?
3. `TilemapCollider2D` có tác dụng gì, còn `CompositeCollider2D` giúp gì khi nhiều ô tường kề nhau?
4. Tại sao Layer Collision Matrix và Sorting Layer là hai hệ cấu hình khác nhau?
5. Khi vẽ sprite kích thước 32×32 px cho Grid ô 1×1, có thể chọn PPU bao nhiêu để kích thước khớp?
6. Vì sao dùng `Tilemap.GetCellCenterWorld` thay vì luôn dùng `Grid.CellToWorld` để đặt prefab?
7. Vì sao nên đọc Move trong `Update` nhưng ghi Rigidbody2D velocity trong `FixedUpdate`?
8. Với Move Speed 4 units/s và timestep 0,02 s, quãng dịch chuyển lý tưởng một tick không va chạm là bao nhiêu?
9. Vì sao không nhân thêm `Time.fixedDeltaTime` vào giá trị vận tốc đã tính theo units/giây?
10. `Action Type`/`Control Type` nào phù hợp khi `ReadValue<Vector2>()`?
11. Nếu project dùng chung InputActionReference cho nhiều component, cần quản lý enable/disable thế nào?
12. Tại sao Crystal dùng `OnTriggerEnter2D`, không phải `OnCollisionEnter`?
13. Vì sao `GemCounter` là class thuần C# thay vì luôn kế thừa MonoBehaviour?
14. `TryAdd()` trả false trong trường hợp nào và điều đó ngăn lỗi gì?
15. Sau khi nhặt 2 tinh thể và chạm Hazard một lần từ 3 HP, trạng thái nào là đúng?
16. Vì sao reset cả `Rigidbody2D.position` và velocity khi respawn?
17. Thời gian miễn sát thương 0,8 s giúp giải quyết tình huống gì?
18. Vì sao Exit không tự mở cho Player dù đã bước vào Trigger nếu Collected chỉ là 2?
19. Nút Restart cần những điều kiện UI/scene nào để làm việc trong Player?
20. Một NUnit test cho `GemCounter` có chứng minh Tilemap Collider chạy đúng không?
21. Vì sao Player build và profiler trên thiết bị đích quan trọng dù Editor chạy mượt?
22. Khi thêm tường nội bộ, điều gì phải được kiểm tra ngoài việc tường đã có hình và collider?

**Gợi ý tự đối chiếu:**

1. Đây là top-down trên XY, không có trọng lực theo Y; bài không phải platformer.
2. Ground có hình nền, không collider; Walls có hình và collider cản Player; sorting chỉ điều khiển thứ tự vẽ.
3. TilemapCollider2D tạo va chạm theo tile; Composite có thể gộp hình/tối ưu tiếp xúc khi cấu hình phù hợp.
4. Layer Matrix quyết định vật lý tương tác; Sorting Layer quyết định hình ảnh trước/sau.
5. **PPU=32**, khi quy ước 32 pixels = 1 Unity unit và Grid cell 1×1.
6. CellToWorld có thể trả gốc/góc ô, còn GetCellCenterWorld giúp đặt ở tâm theo layout.
7. Input xử lý theo frame/update mode, physics mô phỏng theo fixed timestep; tách để tránh thao tác Transform theo render FPS.
8. **0,08 units**, vì 4 × 0,02 = 0,08, khi không bị collider chặn.
9. Vì `Rigidbody2D.velocity/linearVelocity` đã là units/giây; nhân thêm timestep làm sai đơn vị và tốc độ.
10. **Value** và **Vector2**, có keyboard composite/gamepad stick.
11. Có một owner trung tâm hoặc `PlayerInput` quản lý map; không tắt action đang được component khác dùng.
12. Crystal là Collider2D trigger; cần callback 2D, không dùng API va chạm 3D.
13. Để tách logic đếm khỏi Unity lifecycle, unit test nhanh hơn và dễ tái sử dụng.
14. Khi đã đạt Required; ngăn tăng vượt 3 và nhận lặp một vật phẩm.
15. **2/3 crystals, 2 HP**, respawn tại điểm xuất phát nhưng vẫn giữ hai tinh thể đã nhặt.
16. Để trở về spawn không kéo theo động lượng cũ; rotation/angular velocity cũng nên được reset theo thiết kế.
17. Tránh nhiều lần sát thương ngay sau một hit/respawn do trigger/physics events.
18. `ExitPortal2D` kiểm `inventory.HasAllGems` và Session còn Running trước khi gọi Win.
19. EventSystem/UI input, Button OnClick nối Restart, scene được đưa vào build và session reload state đúng.
20. **Không.** Đó là logic thuần C#; cần PlayMode/Player test cho Collider2D và prefab references.
21. Player khác Editor về build settings, input, asset packaging, CPU/GPU, memory và frame pacing.
22. Đường đi tới đủ 3 tinh thể và cửa phải **tồn tại**, không spawn vật phẩm/bẫy bên trong tường hoặc khóa người chơi.

**Kết luận:** một prototype 2D hoàn chỉnh hình thành từ **sự phối hợp có kiểm chứng**: Grid/Tilemap cung cấp bố cục và collider tường, Input System chuyển thiết bị thành Move Vector2, Rigidbody2D giải va chạm theo FixedUpdate, Trigger phát sinh sự kiện, các component state quản lý tinh thể/HP, Session quyết định thắng–thua, còn HUD/camera hiển thị kết quả. Đừng bắt đầu bằng thêm nhiều hiệu ứng: hãy làm **một vòng chơi 0/3 → 3/3 → Exit → Win hoặc 3 HP → 0 → Lose → Restart** thật ổn định, có EditMode/PlayMode tests, sau đó chạy Player trên thiết bị mục tiêu và mới mở rộng thành sản phẩm.
