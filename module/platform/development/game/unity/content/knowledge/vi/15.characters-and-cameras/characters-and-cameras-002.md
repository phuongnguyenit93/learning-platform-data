# Thiết kế di chuyển góc nhìn thứ nhất, thứ ba và nhìn từ trên xuống trong Unity

## Mục tiêu học tập

Trong module **GAME_UNITY**, người học phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab; lập trình C# với `MonoBehaviour`; tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Cùng một nhân vật có thể được điều khiển theo góc nhìn thứ nhất (FPS), góc nhìn thứ ba (TPS) hoặc nhìn từ trên xuống (top-down), nhưng mỗi kiểu có quy tắc **ánh xạ input thành hướng đi, quay nhân vật và bố trí camera** khác nhau.

Bài thuộc chương **Nhân vật và camera**. Sau khi học, bạn có thể:

1. Phân biệt mô hình di chuyển và camera của FPS, TPS và top-down.
2. Dùng vector hướng camera để tính chuyển động trên mặt phẳng XZ mà không đưa nhân vật bay theo độ nghiêng camera.
3. Tổ chức mã thành ba phần: **đọc ý định người chơi → motor di chuyển → camera rig**.
4. Tạo một ví dụ Unity 3D dùng chung `CharacterController` và **Input System** cho cả ba góc nhìn.
5. Xử lý yaw/pitch, tốc độ đường chéo, nhảy/trọng lực, camera clipping và thứ tự cập nhật.
6. Biết lúc nào cần thay `CharacterController` bằng `Rigidbody`, `Rigidbody2D` hoặc một motor chuyên biệt.
7. Kiểm thử bằng số liệu, scene, prefab và player build.

## 1. Một ý định điều khiển, ba cách diễn giải

Người chơi ấn W hoặc đẩy cần trái về phía trước. Tín hiệu sau khi được Input System đọc có thể là `Move=(0,1)`, nhưng hướng di chuyển trong thế giới phụ thuộc kiểu camera.

| Thuộc tính | FPS — góc nhìn thứ nhất | TPS — góc nhìn thứ ba | Top-down — nhìn từ trên xuống |
| --- | --- | --- | --- |
| Camera | Gần vị trí mắt nhân vật | Sau/trên nhân vật, có khoảng cách | Phía trên, nhìn thẳng xuống hoặc nghiêng |
| Đi tới (`Move.y > 0`) | Theo **hướng ngang thân nhân vật** | Theo **hướng nhìn ngang của camera** | Theo trục bản đồ hoặc hướng camera chiếu lên mặt đất |
| Xoay nhân vật | Thường đi theo yaw của góc nhìn | Thường quay về **hướng di chuyển/aim** | Có thể quay theo move, chuột/aim hoặc hướng cố định |
| Xoay camera | Mouse/stick đổi yaw và pitch | Orbit quanh nhân vật, độc lập với hướng thân | Thường giữ góc cố định; có thể zoom/pan/rotate |
| Tình huống | Bắn súng, khám phá trực diện | Phiêu lưu, hành động, platformer 3D | Chiến thuật, ARPG, twin-stick, mô phỏng |
| Thách thức chính | Head/camera clipping, motion sickness, ngắm | Che khuất bởi tường, camera collision | Ánh xạ trục bản đồ, độ sâu, aim/pointer |

**Camera không phải động cơ vật lý.** Camera diễn giải/hiển thị hành động, còn motor quyết định vận tốc, va chạm và giới hạn chuyển động. Đừng đặt toàn bộ logic nhảy, tương tác, quay đầu, âm thanh bước chân và camera trong một script lớn chỉ vì chúng cùng thuộc nhân vật.

```mermaid
flowchart TD
    A["Keyboard / Gamepad / Touch"] --> B["Input Actions: Move, Look, Jump"]
    B --> C["PlayerMovementActions: input adapter"]
    C --> D["CharacterMotor3D: movement, gravity, jump"]
    C --> E["GameCameraRig: yaw, pitch, follow"]
    E -->|"Hướng camera nằm trên XZ"| D
    D --> F["CharacterController + world pose"]
    F --> E
```

Trong sơ đồ, camera rig cung cấp hướng yaw cho motor, còn camera theo dõi vị trí player sau khi motor cập nhật. Việc xác định **chủ sở hữu rotation** giúp tránh script camera và script motor ghi lên cùng một Transform theo hai quy tắc trái ngược.

## 2. Toán chung: từ Vector2 input sang vận tốc thế giới

Giả sử Input System trả `m=(x,y)` với mỗi trục trong khoảng gần `[-1,1]`. Để di chuyển trên sàn 3D **XZ**, ta cần hai vector đơn vị:

- `right`: hướng bên phải trong mặt phẳng XZ.
- `forward`: hướng phía trước trong mặt phẳng XZ.

Khi đó:

\[
\vec{d}=\vec{right}\,m_x+\vec{forward}\,m_y
\]

Sau khi giới hạn độ dài vector về tối đa 1, nhân tốc độ `s`:

\[
\vec{v}_{XZ} = \mathrm{ClampMagnitude}(\vec{d},1)\,s
\]

Với `s=5` world unit/giây và `Move=(1,1)`, nếu hai vector cơ sở vuông góc và đơn vị, độ dài chưa chuẩn hóa là `√2`. Dùng `ClampMagnitude` để chạy chéo không nhanh hơn chạy thẳng.

### Lấy hướng ngang từ camera

Trong một camera 3D, `camera.forward` có thể chứa thành phần Y vì camera đang nhìn xuống. Nếu dùng trực tiếp:

```csharp
Vector3 wrong = cameraTransform.forward * moveSpeed;
```

thì người chơi ấn W có thể bị tính vận tốc **chúi xuống đất**. Với nhân vật chạy trên sàn, chỉ lấy mặt phẳng ngang:

```csharp
Vector3 flatForward = Vector3.ProjectOnPlane(
    cameraTransform.forward, Vector3.up);

if (flatForward.sqrMagnitude > 0.0001f)
    flatForward.Normalize();
```

Khi camera nhìn gần thẳng đứng, `flatForward` gần zero nên cần **hướng fallback**, ví dụ hướng yaw cuối cùng hợp lệ, không gọi `Quaternion.LookRotation(Vector3.zero)`.

Trong ví dụ ở phần mã, camera rig quản lý yaw và cung cấp trực tiếp hướng ngang từ `Quaternion.Euler(0,yaw,0)`. Cách này ổn định ngay cả khi camera thay đổi pitch.

### Chọn world hay local space

- `transform.forward` của player: trục trước **của player** sau rotation.
- `Vector3.forward`: trục Z dương **của thế giới**.
- `cameraRig.FlatForward`: hướng ngang theo yaw **của camera rig**.
- `transform.position`: vị trí trong world space; `localPosition`: vị trí tương đối với parent.

FPS thường dùng hướng ngang của **thân player**. TPS thường dùng hướng ngang của **camera**. Top-down cố định có thể dùng **world axes** cho các nút W/A/S/D. Không trộn world/local position với nhau khi tính độ dời.

## 3. FPS: thân quay theo yaw, camera nhìn theo pitch

Một góc nhìn thứ nhất thông dụng chia rotation thành hai phần:

- **Yaw:** quay trái/phải quanh trục Y, quyết định nhân vật đang hướng về đâu trên mặt đất.
- **Pitch:** nhìn lên/xuống quanh trục X, thường chỉ áp dụng lên camera hoặc pivot đầu, **không nghiêng cả collider nhân vật**.

```text
PlayerRoot                   [CharacterController, yaw quanh Y]
└── CameraPitchPivot          [pitch quanh X]  (mô hình tổ chức)
    └── Camera                [góc nhìn mắt]
```

Trong ví dụ code bên dưới, camera có thể là **GameObject độc lập** thay vì child trực tiếp; camera rig đặt world pose bằng yaw/pitch mỗi `LateUpdate`. Mục tiêu vẫn như nhau: nhân vật không bị ngả cả capsule khi nhìn lên hoặc xuống.

Nếu `Look.y` dương khi người chơi kéo chuột lên, ta muốn pitch giảm để nhìn lên (theo quy ước Euler X của ví dụ):

```csharp
pitch = Mathf.Clamp(
    pitch - lookDeltaY,
    minPitch,
    maxPitch);
```

Chặn góc, chẳng hạn `-70°` đến `70°`, ngăn camera lộn vòng không chủ đích. Yaw có thể tăng/giảm liên tục và không cần clamp cùng kiểu pitch.

**Đặc biệt cho FPS:** vị trí camera nên gần mắt nhưng không vượt qua các vùng va chạm/khuôn mặt của model. Nếu hiển thị đầy đủ mesh đầu người từ bên trong, camera có thể nhìn xuyên mặt. Giải pháp thường là layer culling cho head mesh của người chơi, model tay/vũ khí riêng hoặc rig render phù hợp.

## 4. TPS: camera orbit độc lập, thân hướng về chuyển động

Với TPS, camera thường orbit quanh một **focus point** đặt trên nhân vật, ví dụ ở cao `1.5` world unit so với root. Hai góc yaw/pitch tạo rotation orbit; đặt camera phía sau hướng nhìn một khoảng `distance`:

\[
\vec{p}_{cam}
= \vec{p}_{focus}
- \bigl(R(yaw,pitch)\vec{forward}\bigr)\cdot distance
\]

Khi người chơi ấn W, motor đi theo hướng ngang camera. Khi ấn D, motor đi theo hướng phải. Nếu không di chuyển, thân có thể tiếp tục giữ góc quay cũ trong khi camera vẫn orbit.

```text
            Camera
              \   (orbit, có yaw và pitch riêng)
               \
             Player
          ↗ hướng đi theo camera XZ
```

Để thân quay mượt về hướng đi:

```csharp
Quaternion facing = Quaternion.LookRotation(
    moveWorld,
    Vector3.up);

player.rotation = Quaternion.RotateTowards(
    player.rotation,
    facing,
    turnDegreesPerSecond * Time.deltaTime);
```

Chỉ gọi khi `moveWorld` đủ lớn; vector zero không định nghĩa hướng. `RotateTowards` nhận số **độ tối đa trong một lần cập nhật**, do đó tốc độ quay tính bằng **độ/giây** phải nhân `deltaTime`.

### Camera bị che khuất

TPS dễ gặp trường hợp camera nằm sau tường hoặc nằm trong mesh. Một hệ camera hoàn chỉnh thường cần:

1. Tính vị trí mong muốn của camera.
2. Raycast hoặc spherecast từ focus tới vị trí đó qua **layer môi trường**.
3. Nếu có vật cản, kéo camera lại gần focus và giữ khoảng đệm.
4. Khi vật cản biến mất, trở về khoảng cách mặc định một cách ổn định.
5. **Loại trừ collider của chính player** khỏi truy vấn camera, nếu không camera có thể dính sát nhân vật.

Bài code trước mắt minh họa orbit **chưa có chống che khuất** để người học thấy rõ phần nền tảng. Khi dựng sản phẩm, có thể dùng hệ camera chuyên dụng như **Cinemachine** tương thích phiên bản project và kiểm tra tính năng collision/occlusion phù hợp, thay vì mặc định mọi scene có thể dùng camera orbit thuần túy.

## 5. Top-down: quyết định trục điều khiển trước khi dựng camera

Top-down có ít nhất hai kiểu:

**Top-down với trục bản đồ cố định:** `Move.y > 0` luôn đưa nhân vật về **world +Z** trong game 3D mặt sàn XZ; `Move.x > 0` đi về +X. Camera đặt cao, thường không quay theo input Look.

**Top-down camera-relative:** W luôn đi về phía “trên màn hình” theo hướng camera chiếu lên sàn. Khi camera xoay quanh bản đồ, cách tính hướng phải thay theo camera.

Ví dụ bài sử dụng **top-down với trục bản đồ cố định**. Nhờ vậy, hướng di chuyển không đổi khi người chơi pan/zoom camera. Với camera nhìn nghiêng từ Z âm về gốc, +Z thường tương ứng đi xa camera trên hình.

### Top-down 3D khác 2D XY

Ví dụ thống nhất dùng `CharacterController` trong **thế giới 3D XZ**. Với game sprite 2D truyền thống, player thường di chuyển trong **XY**, dùng `Rigidbody2D`/`Collider2D` và camera orthographic nhìn dọc Z. Không dùng `CharacterController.Move` 3D để thay thế mặc định cho một physics motor 2D: hai hệ vật lý và kiểu collider khác nhau.

Camera orthographic phù hợp với nhiều trò chơi top-down vì kích thước hiển thị không thay theo khoảng cách, nhưng perspective cũng hợp lệ nếu muốn cảm giác chiều sâu. **Projection không quyết định hệ vật lý**.

## 6. Chọn motor: CharacterController hay Rigidbody?

Một nhân vật 3D có thể được điều khiển bằng nhiều mô hình:

| Motor | Phù hợp | Lưu ý |
| --- | --- | --- |
| `CharacterController` | Nhân vật đi bộ có va chạm và quy tắc di chuyển do code chủ động định nghĩa | Không tự chịu lực/trọng lực như Rigidbody dynamic; phải tính chuyển động Y |
| `Rigidbody` dynamic | Nhân vật/xe/vật thể cần tương tác lực, va chạm và physics solver | Lệnh vận động nên tích hợp với physics timestep, không ghi Transform tùy ý mỗi frame |
| `Rigidbody` kinematic | Nhân vật/cơ cấu có quỹ đạo do code điều khiển nhưng vẫn cần body 3D | Phải tự quản lý logic tiếp xúc, vận tốc và phản hồi |
| `Rigidbody2D` | Nhân vật vật lý 2D XY | Dùng Collider2D/API 2D; không tương tác contact trực tiếp với collider 3D |
| Motor tùy biến / package | Dự án có yêu cầu networking, parkour, deterministic gameplay, animation phức tạp | Cần đánh giá vòng đời, chi phí và tính tương thích |

Ví dụ thực hành dùng **`CharacterController`** cho FPS, TPS và top-down **3D** để tập trung vào sự khác biệt của hướng input và camera. Nó không phải giải pháp tự động cho mọi game hoặc yêu cầu mạng nhiều người chơi.

Với `CharacterController`, phương thức `Move(displacement)` nhận **độ dời** trong world space. Nó không tự nhân `Time.deltaTime` và không tự áp trọng lực. Nếu quên tính vận tốc dọc Y, nhân vật có thể không rơi xuống mặt đất.

## 7. Kiến trúc ví dụ: một motor, một camera rig, một input adapter

Tạo ba script:

```text
Assets/Scripts/Player/
├── GameCameraRig.cs          ← chọn kiểu camera, điều khiển yaw/pitch
├── CharacterMotor3D.cs       ← hướng đi, CharacterController, nhảy
└── PlayerMovementActions.cs  ← đọc Input Actions và gọi hai thành phần trên
```

Scene:

```text
MovementLab
├── Ground                   [BoxCollider]
├── Player                   [CharacterController]
│   ├── CharacterMotor3D
│   ├── PlayerInput
│   └── PlayerMovementActions
├── Main Camera              [Camera, GameCameraRig]
└── Directional Light
```

**Quy ước cố định cho mã:**

- Thế giới 3D, sàn nằm trên XZ, trục Y hướng lên.
- Player root có world position đại diện cho thân; `CharacterController` đặt `Center=(0,1,0)`, `Height=2`, `Radius≈0.4` và đứng trên sàn ở Y≈0.
- `GameCameraRig` tham chiếu `Player` và được gắn trên **Main Camera độc lập**, không parent dưới player.
- `Gameplay/Move` cung cấp `Vector2`, `Gameplay/LookDelta` cung cấp delta chuột, `Gameplay/LookRate` cung cấp tốc độ/độ nghiêng stick, `Gameplay/Jump` là Button.
- Một `PlayerMovementActions.Update` gọi `ApplyLook` **trước** `TickMovement` trong cùng frame. Camera đặt world pose ở `LateUpdate`.
- Scene chỉ có **một** PlayerInput điều khiển player trong ví dụ. Multiplayer và các camera riêng từng player cần thêm bước pairing.

## 8. Mã C#: camera rig hỗ trợ ba góc nhìn

Tạo `GameCameraRig.cs` và gắn vào **Main Camera**:

```csharp
using UnityEngine;

public enum CameraViewMode
{
    FirstPerson,
    ThirdPerson,
    TopDown
}

public sealed class GameCameraRig : MonoBehaviour
{
    [SerializeField] private Transform player;
    [SerializeField] private CameraViewMode viewMode =
        CameraViewMode.ThirdPerson;

    [Header("Look")]
    [SerializeField, Min(0f)] private float mouseDegreesPerPixel = 0.08f;
    [SerializeField, Min(0f)] private float stickDegreesPerSecond = 150f;
    [SerializeField] private float initialPitch = 15f;
    [SerializeField] private float minPitch = -70f;
    [SerializeField] private float maxPitch = 70f;

    [Header("Camera positions")]
    [SerializeField] private float eyeHeight = 1.65f;
    [SerializeField] private float focusHeight = 1.5f;
    [SerializeField, Min(0.1f)] private float thirdPersonDistance = 4f;
    [SerializeField, Min(1f)] private float topDownHeight = 12f;
    [SerializeField, Min(0.1f)] private float topDownBack = 6f;

    private float yaw;
    private float pitch;

    public CameraViewMode ViewMode => viewMode;

    public Vector3 FlatForward =>
        Quaternion.Euler(0f, yaw, 0f) * Vector3.forward;

    public Vector3 FlatRight =>
        Quaternion.Euler(0f, yaw, 0f) * Vector3.right;

    private void Awake()
    {
        if (player == null)
        {
            Debug.LogError("Camera rig has no player.", this);
            enabled = false;
            return;
        }

        yaw = player.eulerAngles.y;
        pitch = Mathf.Clamp(initialPitch, minPitch, maxPitch);
    }

    // mouseDelta: số pixel thay đổi; stick: mức nghiêng [-1, 1].
    public void ApplyLook(
        Vector2 mouseDelta,
        Vector2 stick,
        float deltaTime)
    {
        if (!enabled || viewMode == CameraViewMode.TopDown)
            return;

        float yawStep =
            mouseDelta.x * mouseDegreesPerPixel +
            stick.x * stickDegreesPerSecond * deltaTime;

        float pitchStep =
            mouseDelta.y * mouseDegreesPerPixel +
            stick.y * stickDegreesPerSecond * deltaTime;

        yaw += yawStep;
        pitch = Mathf.Clamp(
            pitch - pitchStep, minPitch, maxPitch);

        if (viewMode == CameraViewMode.FirstPerson)
            player.rotation = Quaternion.Euler(0f, yaw, 0f);
    }

    private void LateUpdate()
    {
        if (player == null) return;

        Vector3 root = player.position;

        if (viewMode == CameraViewMode.FirstPerson)
        {
            transform.SetPositionAndRotation(
                root + Vector3.up * eyeHeight,
                Quaternion.Euler(pitch, yaw, 0f));
        }
        else if (viewMode == CameraViewMode.ThirdPerson)
        {
            Quaternion orbit = Quaternion.Euler(pitch, yaw, 0f);
            Vector3 focus = root + Vector3.up * focusHeight;
            Vector3 desired = focus -
                orbit * Vector3.forward * thirdPersonDistance;

            // Bản cơ sở: chưa chống camera xuyên tường.
            transform.SetPositionAndRotation(desired, orbit);
        }
        else // TopDown: góc cao cố định, trục di chuyển world XZ.
        {
            Vector3 focus = root + Vector3.up * focusHeight;
            Vector3 desired = focus +
                new Vector3(0f, topDownHeight, -topDownBack);

            transform.position = desired;
            transform.rotation = Quaternion.LookRotation(
                focus - desired, Vector3.up);
        }
    }
}
```

**Cần hiểu bốn chi tiết:**

1. `mouseDegreesPerPixel` không nhân `deltaTime` vì mouse delta đã là độ thay đổi theo lượt cập nhật; `stickDegreesPerSecond` có nhân thời gian vì cần nghiêng thể hiện một tốc độ quay liên tục. Độ nhạy là tham số để tinh chỉnh trên thiết bị đích.
2. `FlatForward` và `FlatRight` được tính **từ yaw mới nhất**, không cần đọc rotation camera của frame trước. Vì thế TPS motor có thể nhận hướng camera ngay trong cùng `Update`.
3. FPS xoay root theo yaw; pitch chỉ nằm ở camera. TPS **không** xoay root trong `ApplyLook`, vì motor sẽ quyết định hướng thân khi di chuyển.
4. Top-down dùng góc cao nghiêng về phía bản đồ, **không phải nhìn thẳng đứng 90°**. Nếu muốn camera đúng vuông góc xuống sàn, cần chọn vector up cho rotation một cách rõ ràng, tránh `LookRotation` với hướng nhìn song song ngược `Vector3.up`.

**Giới hạn rõ ràng:** code chưa có camera collision, smooth follow, zoom, cursor lock, tránh che khuất, screen shake hoặc cinematic blending. Những phần đó là bước mở rộng, không nên trộn vào công thức tọa độ cơ bản ngay đầu bài.

## 9. Mã C#: CharacterController motor không đọc thiết bị

Tạo `CharacterMotor3D.cs` trên **Player**:

```csharp
using UnityEngine;

[RequireComponent(typeof(CharacterController))]
public sealed class CharacterMotor3D : MonoBehaviour
{
    [SerializeField] private GameCameraRig cameraRig;
    [SerializeField, Min(0f)] private float moveSpeed = 5f;
    [SerializeField, Min(0f)] private float turnSpeed = 540f;
    [SerializeField, Min(0f)] private float jumpHeight = 1.5f;
    [SerializeField] private float gravity = -20f;

    private CharacterController controller;
    private float verticalSpeed;

    private void Awake()
    {
        controller = GetComponent<CharacterController>();
    }

    public void TickMovement(
        Vector2 rawInput,
        bool jumpPressed,
        float deltaTime)
    {
        if (cameraRig == null || controller == null ||
            deltaTime <= 0f)
            return;

        Vector2 input = Vector2.ClampMagnitude(rawInput, 1f);
        Vector3 move;

        switch (cameraRig.ViewMode)
        {
            case CameraViewMode.FirstPerson:
                move = transform.right * input.x +
                       transform.forward * input.y;
                break;

            case CameraViewMode.ThirdPerson:
                move = cameraRig.FlatRight * input.x +
                       cameraRig.FlatForward * input.y;
                break;

            default: // Top-down: trục world +X và +Z cố định.
                move = Vector3.right * input.x +
                       Vector3.forward * input.y;
                break;
        }

        move.y = 0f;
        move = Vector3.ClampMagnitude(move, 1f);

        // TPS và top-down: thân hướng về chiều di chuyển.
        if (cameraRig.ViewMode != CameraViewMode.FirstPerson &&
            move.sqrMagnitude > 0.0001f)
        {
            Quaternion facing = Quaternion.LookRotation(
                move, Vector3.up);

            transform.rotation = Quaternion.RotateTowards(
                transform.rotation,
                facing,
                turnSpeed * deltaTime);
        }

        if (controller.isGrounded && verticalSpeed < 0f)
            verticalSpeed = -2f;

        if (jumpPressed && controller.isGrounded &&
            gravity < 0f && jumpHeight > 0f)
        {
            verticalSpeed = Mathf.Sqrt(
                jumpHeight * -2f * gravity);
        }

        verticalSpeed += gravity * deltaTime;

        Vector3 velocity =
            move * moveSpeed +
            Vector3.up * verticalSpeed;

        controller.Move(velocity * deltaTime);
    }
}
```

### Vì sao cách tách này hữu ích?

`CharacterMotor3D` không biết người chơi nhấn phím W, tay cầm trái hay nút cảm ứng. Motor chỉ nhận **`Vector2 input`**, tín hiệu `jumpPressed` và khoảng thời gian `deltaTime`. Thay binding trên Input System sẽ không làm thay đổi công thức movement.

- FPS: `transform.forward` và `transform.right` theo yaw của player được camera rig cập nhật.
- TPS: hướng đi theo yaw của camera; thân quay dần về hướng đi.
- Top-down: W luôn theo world +Z, D luôn theo world +X; thân quay về hướng chuyển động trong bản demo.
- `ClampMagnitude` giữ tốc độ analog và tránh chạy nhanh hơn khi nhấn W+D.
- `CharacterController.isGrounded` cùng phép tính gravity giúp minh họa nhảy; `CharacterController.Move` được gọi một lần mỗi lượt `TickMovement`.

**Giới hạn motor:** chưa có coyote time, jump buffering nâng cao, slope tùy biến, stamina, trượt, bám tường, leo thang hoặc điều khiển khi bị knockback. `isGrounded` phản ánh trạng thái tiếp xúc gần nhất của CharacterController và có thể cần quy tắc bổ sung khi đi xuống mép dốc. `gravity < 0` là giả định của thế giới bài học.

`moveSpeed` có đơn vị **world unit/giây**; `turnSpeed` có đơn vị **độ/giây**; `gravity` có đơn vị **world unit/giây²**. Không nhân thêm `deltaTime` ngoài phép đổi vận tốc thành độ dời ở cuối hàm.

## 10. Mã C#: Input System adapter cho Move, Look và Jump

Trong Project, cài **Input System package** nếu cần, rồi tạo `GameControls.inputactions` có map `Gameplay`:

| Action | Type / expected value | Binding gợi ý |
| --- | --- | --- |
| `Move` | Value / Vector2 | WASD 2D Vector composite; `<Gamepad>/leftStick` |
| `LookDelta` | Pass Through / Vector2 | `<Mouse>/delta` |
| `LookRate` | Value / Vector2 | `<Gamepad>/rightStick` |
| `Jump` | Button | `<Keyboard>/space`; `<Gamepad>/buttonSouth` |

**Vì sao chia Look thành hai action?** Cùng là `Vector2` nhưng mouse delta biểu diễn **độ dịch chuyển pointer theo lượt cập nhật**, còn gamepad right stick biểu diễn **mức nghiêng liên tục**. Nếu đưa cả hai vào một action và nhân `deltaTime` giống nhau, độ nhạy thường sai. Tầng input tách nguồn dữ liệu có khác biệt đơn vị; camera rig vẫn nhận hai **giá trị trừu tượng**, không gọi thẳng `Mouse.current` hay `Gamepad.current`.

Thêm `PlayerInput` vào Player, gán asset `GameControls`, chọn **Default Action Map = Gameplay**. Adapter sau đây sử dụng cách **polling action** mỗi `Update`, không yêu cầu PlayerInput Notification Behavior cụ thể.

Tạo `PlayerMovementActions.cs` trên Player:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(PlayerInput))]
[RequireComponent(typeof(CharacterMotor3D))]
public sealed class PlayerMovementActions : MonoBehaviour
{
    [SerializeField] private GameCameraRig cameraRig;

    private PlayerInput playerInput;
    private CharacterMotor3D motor;

    private InputAction move;
    private InputAction lookDelta;
    private InputAction lookRate;
    private InputAction jump;

    private void Awake()
    {
        playerInput = GetComponent<PlayerInput>();
        motor = GetComponent<CharacterMotor3D>();
    }

    private void Start()
    {
        if (cameraRig == null || playerInput.actions == null)
        {
            Debug.LogError("Missing camera rig or input asset.", this);
            enabled = false;
            return;
        }

        InputActionAsset actions = playerInput.actions;

        move = actions.FindAction("Gameplay/Move", false);
        lookDelta = actions.FindAction("Gameplay/LookDelta", false);
        lookRate = actions.FindAction("Gameplay/LookRate", false);
        jump = actions.FindAction("Gameplay/Jump", false);

        if (move == null || lookDelta == null ||
            lookRate == null || jump == null)
        {
            Debug.LogError("Missing a Gameplay action.", this);
            enabled = false;
        }
    }

    private void Update()
    {
        if (move == null || cameraRig == null || motor == null)
            return;

        float dt = Time.deltaTime;

        cameraRig.ApplyLook(
            lookDelta.ReadValue<Vector2>(),
            lookRate.ReadValue<Vector2>(),
            dt);

        motor.TickMovement(
            move.ReadValue<Vector2>(),
            jump.WasPressedThisFrame(),
            dt);
    }
}
```

**Thiết lập bắt buộc:** component `PlayerInput` phải đang active, map Gameplay được enable theo cấu hình của nó và bốn actions có đúng tên/kiểu. Chỉ một adapter điều khiển motor/camera trong demo; không đồng thời thêm script thứ hai cũng gọi `TickMovement`, vì sẽ khiến nhân vật di chuyển hai lần mỗi frame.

### Khi nào dùng callback thay polling?

Ví dụ sử dụng `WasPressedThisFrame()` để tiêu thụ Jump trong `Update` khi Input System cập nhật theo chế độ phù hợp. Với Rigidbody motor chạy ở `FixedUpdate` hoặc game có input buffering/coyote time, nên **đệm lệnh nhấn** từ callback/input update rồi tiêu thụ theo physics step; không giả định một nút nhấn rất nhanh luôn trùng một lần FixedUpdate.

Với pause menu, nên có map **UI** và cơ chế chuyển `PlayerInput.currentActionMap` phù hợp. Khi Gameplay bị disable, adapter cần ngừng gửi lệnh di chuyển. Đối với hệ lớn, tách trách nhiệm input reader, state machine và motor rõ ràng hơn là bật/tắt tùy ý mọi action từ nhiều script.

## 11. Hướng dẫn dựng scene và chạy ba chế độ

### A. Chuẩn bị chung

1. Tạo scene `MovementLab`, một sàn Cube có `BoxCollider`, kích thước đủ lớn.
2. Tạo root `Player` ở vị trí vừa sát mặt sàn, thêm `CharacterController`. Ví dụ `Height=2`, `Center=(0,1,0)`, `Radius=0.4`; không cho capsule bắt đầu xuyên collider sàn.
3. Thêm `CharacterMotor3D`, `PlayerInput` và `PlayerMovementActions`; gán các references như trong ví dụ.
4. Đặt **Main Camera** độc lập với Player, gắn `GameCameraRig`, kéo root Player vào field `player`.
5. Kéo Main Camera vào field `cameraRig` của cả CharacterMotor3D và PlayerMovementActions (kéo GameObject để Unity lấy component tương ứng).
6. Gán `GameControls.inputactions` cho PlayerInput, kiểm tra default map `Gameplay` và binding.
7. Đảm bảo scene chỉ có một **AudioListener** đang active, thường nằm trên Main Camera.

### B. Thử FPS

- Chọn `GameCameraRig.View Mode = FirstPerson`.
- Đặt `initialPitch=0` và `eyeHeight≈1.65` với capsule cao 2.
- Play, thử WASD/left stick: nhân vật đi theo hướng thân; kéo chuột hoặc nghiêng right stick: yaw đổi hướng player, pitch nhìn lên/xuống.
- Kiểm tra player root **không ngả theo pitch**; chỉ camera đổi góc dọc.
- Nếu camera nằm trong đầu model của Player, thử ẩn mesh đầu khỏi layer nhìn của camera hoặc dùng model FPS phù hợp; không xóa Collider chỉ để xử lý mesh che màn hình.

### C. Thử TPS

- Stop Play, chọn `View Mode = ThirdPerson`.
- Đặt `initialPitch≈15°`, `focusHeight≈1.5`, `thirdPersonDistance≈4`.
- Play: camera ở phía sau player, orbit khi kéo chuột/right stick; giữ W để đi theo hướng nhìn camera **trên XZ**.
- Thử vừa orbit vừa đứng yên: camera quay quanh player nhưng thân **không bắt buộc** quay theo camera.
- Thử W+D: tốc độ tổng thể không vượt `moveSpeed`; thân xoay về vector đi với `turnSpeed`.

### D. Thử top-down

- Stop Play, chọn `View Mode = TopDown`.
- Đặt `topDownHeight=12`, `topDownBack=6`; camera nhìn xuống theo góc cao cố định.
- Play: W luôn đi theo **world +Z**, D theo +X. Nhân vật quay theo chiều đi; Look input không orbit camera trong bản demo.
- Nếu muốn top-down xoay camera theo bản đồ, cần thiết kế lại ý nghĩa `Move` là world-relative hay camera-relative và cập nhật cả vector điều khiển lẫn UX một cách nhất quán.

**Lưu ý:** ví dụ này có jump cho cả ba chế độ để tái sử dụng motor. Trong game top-down thuần, có thể không cần Jump và nên tắt binding/logic trong cấu hình riêng thay vì ép mọi thể loại có cùng cơ chế gameplay.

## 12. Camera mượt, tránh vật cản và thứ tự cập nhật

### Thứ tự xử lý tránh giật

Trong ví dụ, `PlayerMovementActions.Update` xử lý input, yaw/pitch và di chuyển player. `GameCameraRig.LateUpdate` theo dõi vị trí cuối của player. Vì vậy, camera không được cố gắng theo dõi **trước khi motor đã di chuyển trong cùng frame**.

Với Rigidbody dynamic, player thường cập nhật trong physics timestep, còn camera render mỗi frame. Khi cần mượt có thể dùng `Rigidbody.interpolation` hoặc hệ camera cập nhật tương ứng, nhưng cần kiểm tra latency và va chạm thực tế. **Không cập nhật cùng một Rigidbody bằng cả Transform ở Update và physics ở FixedUpdate** nếu chúng là hai chủ thể độc lập.

### Smoothing khác tốc độ thực

`Vector3.SmoothDamp` hoặc lerp có thể làm camera tới vị trí mục tiêu mềm hơn, nhưng cũng gây **độ trễ hình ảnh**. Không nên dùng smoothing như cách che giấu movement bị giật vì physics timestep sai. Trước khi thêm smoothing, hãy xác nhận nhân vật đi đúng quãng đường theo thời gian và camera đang lấy đúng vị trí.

### Camera obstruction

Trong TPS, nếu focus bị một bức tường che, một cách thường gặp là dùng spherecast từ focus đến vị trí camera mong muốn:

```csharp
// Mã minh họa ý tưởng, không phải một camera controller đầy đủ.
Vector3 from = focus;
Vector3 delta = desiredCameraPosition - from;
float distance = delta.magnitude;

if (distance > 0.001f &&
    Physics.SphereCast(
        from, 0.2f, delta / distance,
        out RaycastHit hit, distance, obstacleMask,
        QueryTriggerInteraction.Ignore))
{
    Vector3 corrected = from +
        (delta / distance) *
        Mathf.Max(0f, hit.distance - 0.1f);

    // Dùng corrected làm vị trí camera tạm thời.
}
```

**Điều kiện:** `obstacleMask` chỉ gồm layer môi trường chắn camera; loại trừ player và trigger không liên quan. Ray/spherecast này hoạt động trong **Physics 3D**, phù hợp với scene CharacterController ở bài. Một game physics 2D XY dùng truy vấn `Physics2D` thay thế. Mẫu trên không tự giải quyết mọi trường hợp focus nằm **bên trong collider**, góc hẹp, chuyển động nhanh hoặc camera mượt trở ra; cần kiểm thử scene thực.

### Góc nhìn và phép chiếu

| Thuộc tính | Tác động |
| --- | --- |
| **Field of View** (perspective) | Góc nhìn rộng/hẹp, cảm nhận tốc độ, méo phối cảnh ở rìa |
| **Orthographic Size** | Kích thước vùng quan sát theo chiều dọc trong orthographic |
| **Near Clip Plane** | Mặt cắt gần; quá lớn có thể cắt vật gần camera |
| **Camera Culling Mask** | Layer nào được hiển thị, không quyết định collision |
| **Target / viewport / aspect ratio** | Bố cục hình trên màn hình, ảnh hưởng UX và aim |

Với FPS, FOV quá hẹp hoặc chuyển động camera mạnh có thể gây khó chịu. Với top-down, camera orthographic thường giúp định vị vật thể ổn định khi di chuyển, nhưng yêu cầu game có chiều sâu quyết định chọn projection thực tế.

## 13. Những lỗi phổ biến và cách sửa

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| FPS ấn W nhưng player bay xuống | Dùng `camera.forward` gồm thành phần Y | Dùng yaw của thân hoặc chiếu hướng về XZ |
| FPS nhìn lên thì cả nhân vật ngửa | Gán pitch vào root có Collider | Đặt pitch ở camera/pivot, yaw ở root |
| TPS đi về hướng lạ khi quay camera | Dùng world axes hoặc hướng camera frame cũ | Tính basis ngang từ yaw camera trong lượt xử lý input |
| TPS camera xuyên tường | Orbit không có kiểm tra vật cản | Spherecast/camera collision, loại trừ player layer |
| TPS nhân vật quay giật | Gán rotation ngay lập tức hoặc nhiều script ghi pose | `RotateTowards` và quy ước owner rotation |
| Top-down bấm W đi sai chiều so với màn hình | Trục world và hướng camera không khớp quy ước | Xác định world-relative hay camera-relative ngay từ thiết kế |
| Di chuyển chéo nhanh hơn | Không clamp vector WASD | `Vector2.ClampMagnitude(input,1)` |
| Gamepad nghiêng nhẹ vẫn chạy max speed | Luôn normalize input khác zero | Clamp để giữ độ lớn analog |
| Camera jitter khi player dùng Rigidbody | Timestep camera và physics lệch; thiếu interpolation phù hợp | Xem Update/FixedUpdate/LateUpdate |
| Player không rơi/nhảy | Tưởng CharacterController tự có gravity | Tính verticalSpeed và truyền vào `Move` |
| Camera nhìn từ trong đầu nhân vật | Mesh/head layer che FPS camera | Dùng renderer culling/model phù hợp |
| Bấm Jump nhưng không phản hồi | Grounded false, action chưa enable, jumpHeight/gravity sai | Kiểm tra Motor và Input Actions riêng |
| Gamepad Look quá nhanh hoặc quá chậm | Mouse delta bị xử lý cùng đơn vị stick | Tách LookDelta/LookRate và độ nhạy |
| Chuyển scene mất camera target | GameObject player bị hủy, reference cũ | Gán lại rig/motor theo vòng đời scene |
| UI nhận input nhưng player vẫn chạy | Gameplay action map vẫn active | Chuyển map/cấm motor xử lý khi UI mở |

**Cách debug hiệu quả:** xác nhận `Move/Look/Jump` có giá trị → kiểm tra vector world direction → kiểm tra `CharacterController.Move` → kiểm tra player pose → kiểm tra camera pose/occlusion. Đừng chỉnh camera sensitivity để chữa lỗi mapping hướng di chuyển.

## 14. Ma trận kiểm thử ba góc nhìn

| Mã | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| CC-01 | FPS, yaw=0°, `Move=(0,1)` | Đi world +Z (không đổi Y do input ngang) |
| CC-02 | FPS, yaw=90°, `Move=(0,1)` | Đi gần world +X |
| CC-03 | FPS, kéo chuột nhìn lên | Pitch đổi; root không bị nghiêng |
| CC-04 | TPS, camera yaw=90°, `Move=(0,1)` | Đi world +X, thân quay dần về +X |
| CC-05 | TPS, orbit khi `Move=(0,0)` | Camera xoay; thân không quay chỉ do orbit |
| CC-06 | Top-down, `Move=(0,1)` | Đi world +Z dù góc camera ở cao |
| CC-07 | Bấm W+D | Độ dài input sau clamp không vượt 1 |
| CC-08 | Gamepad stick mức 0.25 | Vận tốc ngang khoảng 0.25 × moveSpeed, nếu không bị collision |
| CC-09 | Nhảy trên đất bằng `CharacterController` | Có chuyển động Y theo gravity, không nhảy vô hạn khi giữ nút |
| CC-10 | Bỏ reference cameraRig | Motor bỏ qua tick an toàn; cần báo cấu hình thiếu trước phát hành |
| CC-11 | TPS tiến sát tường | Nhận diện camera bị che trong bản cơ sở; bản nâng cấp có camera collision |
| CC-12 | Enable/disable input hoặc mở UI | Không phát input gameplay ngoài ngữ cảnh |
| CC-13 | Chạy ở FPS khác nhau | Quãng đường/giây gần tương đương nếu điều kiện như nhau |
| CC-14 | Build trên thiết bị đích | Input, tốc độ, camera và bộ nhớ hoạt động đúng |

Dùng **Unity Profiler** đo thời gian của input/movement/camera, rendering và vật lý trên thiết bị đích. Với scene đông nhân vật, việc mỗi GameObject chạy nhiều camera follow hoặc raycast mỗi frame có thể gây chi phí lớn; chỉ player đang được điều khiển thường cần camera rig chính. Kiểm tra cả màn hình tỷ lệ khác, chuột/gamepad/touch và tình huống pause hoặc mất focus.

## 15. Bài tập tổng hợp và tự đối chiếu

**Đề bài:** xây dựng scene `MovementLab` với một Player, một Ground, một Main Camera và Input Action asset như các phần trên. Nhân vật có `moveSpeed=5` unit/giây, `turnSpeed=540°/giây`, `jumpHeight=1.5`, `gravity=-20` unit/giây². Giả định player đi trên XZ, không gặp tường; xét riêng đoạn di chuyển ngang với input giữ liên tục trong một giây.

### Yêu cầu

1. Dựng một prefab `Player` có `CharacterController`, `PlayerInput`, `CharacterMotor3D` và `PlayerMovementActions`; scene chứa Main Camera có `GameCameraRig`.
2. Thiết lập `Gameplay/Move`, `LookDelta`, `LookRate` và `Jump`, gán các references trong Inspector.
3. Kiểm tra FPS ở yaw `0°` rồi `90°`: giữ W một giây và ghi lại hướng/quãng đường ngang.
4. Chuyển TPS, giữ player đứng yên và orbit 90°, sau đó giữ W. Kiểm tra hướng đi dựa trên yaw camera.
5. Chuyển top-down cố định, giữ W và D cùng lúc. Đo tốc độ ngang; giải thích vì sao không được lớn hơn 5.
6. Thêm một bức tường giữa camera TPS và nhân vật. Mô tả cách dùng spherecast/layer mask để điều chỉnh camera.
7. Kiểm tra Jump từ mặt đất và khi đang ở trên không; mô tả giới hạn của motor hiện tại.
8. Chạy player build trên một thiết bị mục tiêu nếu có và ghi nhận FPS, motion/camera jitter, khả năng điều khiển và chi phí raycast nếu bổ sung.

### Tự đối chiếu

**A. FPS yaw=0°, giữ `Move=(0,1)` một giây, speed=5 sẽ đi ngang theo vector nào?**

Hướng là `Vector3.forward=(0,0,1)` nên độ dời ngang lý tưởng là **(0,0,5)** unit. Vận tốc Y do trọng lực được xét riêng; không kết luận toàn bộ vị trí world thay đổi đúng (0,0,5) khi đang rơi.

**B. FPS yaw=90° thì giữ W theo hướng nào?**

Hướng ngang của thân gần `Vector3.right=(1,0,0)` nên độ dời ngang lý tưởng khoảng **(5,0,0)** unit trong một giây.

**C. TPS camera yaw=90° nhưng thân đang quay về +Z, giữ W sẽ đi đâu?**

Đi theo **+X** do hướng camera trên XZ; motor đồng thời xoay thân dần về hướng đi. Thân chưa quay xong không bắt buộc làm hướng di chuyển lệch, vì motor lấy `FlatForward` của camera rig.

**D. Top-down giữ W+D, tốc độ tổng thể theo ví dụ bằng bao nhiêu?**

Input `(1,1)` có độ dài `√2`; sau `ClampMagnitude(...,1)`, vector có độ dài 1. Vận tốc ngang có độ lớn **5 unit/giây**, không phải `5√2≈7.07`.

**E. Vì sao không dùng `Camera.forward` đầy đủ để di chuyển trên sàn?**

Vì camera có pitch nên forward có thành phần Y, trong khi di chuyển trên sàn cần vector nằm trên **XZ**. Chỉ dùng yaw hoặc chiếu vector lên mặt phẳng rồi chuẩn hóa có kiểm tra zero.

**F. Vì sao FPS pitch không nên đặt vào player root?**

Vì sẽ nghiêng cả `CharacterController` và cấu trúc gameplay theo góc nhìn, gây cảm giác/va chạm sai. Root thường chỉ xoay yaw, camera/pivot xử lý pitch.

**G. Khi muốn game top-down thực sự dùng physics 2D XY, có thể giữ nguyên motor này không?**

Không nên. Motor này dùng `CharacterController` và vector 3D trên XZ. Một game physics 2D sẽ dùng `Rigidbody2D`/`Collider2D`, hướng `Vector2` trên XY và hệ vật lý 2D tương ứng; tư duy tách input/motor/camera vẫn tái sử dụng được.

## 16. Ghi nhớ

- **FPS:** input di chuyển theo hướng ngang của player; yaw quay thân, pitch quay góc nhìn.
- **TPS:** input thường theo yaw camera; thân có thể quay theo hướng di chuyển; cần tính tới camera obstruction.
- **Top-down:** xác định rõ điều khiển theo world axes hay camera axes; chọn 3D XZ hoặc 2D XY theo cơ chế va chạm thực sự.
- **Motor:** dùng chuyển động và collider phù hợp, tách khỏi input vật lý; `CharacterController.Move` cần độ dời đã nhân thời gian và phần gravity do code tính.
- **Camera rig:** quản lý yaw/pitch/follow trong đúng pha cập nhật, không để nhiều component ghi rotation cùng lúc.
- **Kiểm thử:** xác nhận mapping bằng vector và quãng đường, sau đó mới đánh giá animation, camera mượt, vật cản và cảm giác điều khiển.

Một thiết kế nhân vật vững chắc tách rõ **“người chơi muốn đi đâu?”**, **“motor cho phép đi như thế nào?”** và **“camera cho thấy điều gì?”**. Ranh giới đó giúp cùng một dự án **GAME_UNITY** thay đổi góc nhìn, thêm gamepad hoặc cảm ứng, phát triển prefab nhân vật và tối ưu hiệu năng mà không phải viết lại toàn bộ gameplay.
