# Kết hợp hướng nhìn, hướng di chuyển và hệ tọa độ camera trong Unity

Trong game góc nhìn thứ ba, phím **W** thường có nghĩa là “đi về phía trước **theo hướng camera đang quan sát**”, chứ không phải luôn đi theo trục Z của thế giới. Khi camera xoay quanh nhân vật, cùng một phím W phải đưa nhân vật sang một hướng khác. Nhưng camera thường nghiêng xuống đất: nếu lấy trực tiếp `camera.forward` làm hướng đi, nhân vật có thể bị kéo **chui xuống đất**.

Bài thuộc chương **Nhân vật và camera** của **GAME_UNITY**, kết nối tổ chức Scene/GameObject, prefab nhân vật, C# và `MonoBehaviour`, chuyển động, vật lý và hiển thị camera trên thiết bị đích. Nội dung tập trung vào toán học tọa độ và cách phối hợp trách nhiệm giữa **input → hướng camera → hướng di chuyển → hướng quay nhân vật → vị trí camera**, với ví dụ đủ để xây một prototype.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt hệ **world**, **local**, **camera** và hệ tọa độ **mặt phẳng chuyển động**.
2. Chuyển input Vector2 thành hướng world nằm trên mặt đất, không vô tình lấy thành phần nghiêng của camera.
3. Giải thích quan hệ giữa **camera yaw/pitch**, hướng nhân vật nhìn, hướng chạy và hướng ngắm.
4. Viết một `CharacterController` di chuyển theo camera, có xoay về hướng chạy theo tốc độ góc/giây.
5. Cấu hình camera orbit góc nhìn thứ ba, đặt cập nhật camera vào `LateUpdate` và nhận biết bài toán vật cản.
6. Điều chỉnh mô hình cho **first-person**, **top-down** và **lock-on/strafe** mà không gộp tất cả logic vào một script.
7. Kiểm thử ánh xạ input/camera bằng ví dụ số và các test EditMode.

## 2. Các hệ tọa độ và ba hướng không phải lúc nào cũng giống nhau

| Khái niệm | Được định nghĩa từ | Ví dụ |
| --- | --- | --- |
| **World axes** | `Vector3.right = (1,0,0)`, `Vector3.up = (0,1,0)`, `Vector3.forward = (0,0,1)`. | Trong Scene 3D, quy ước Y là chiều thẳng đứng. |
| **Local axes** | `transform.right`, `transform.up`, `transform.forward` sau khi Transform quay. | Nhân vật xoay sang phải thì `transform.forward` cũng đổi. |
| **Camera axes** | `camera.transform.right/up/forward`. | Camera xoay làm ý nghĩa “đi lên màn hình” thay đổi. |
| **Ground movement plane** | Mặt phẳng được chọn cho gameplay, thường là XZ với pháp tuyến `Vector3.up`. | Chạy trên sân phẳng, không bay lên theo pitch của camera. |
| **Facing** | Hướng thân nhân vật/visual đang quay. | Khi lock-on, thân nhìn kẻ địch nhưng chân chạy sang ngang. |
| **Aiming** | Tia ngắm hoặc hướng vũ khí, có thể gồm pitch. | Nhìn lên mục tiêu trên cao nhưng vẫn đi trên mặt đất. |

Ví dụ một camera nghiêng xuống có `forward = (0, -0.6, 0.8)`. Đây là hướng nhìn hợp lệ, dài 1 đơn vị, nhưng không phù hợp để cộng thẳng vào vị trí nhân vật khi di chuyển trên đất. Hướng chạy theo camera sau khi loại thành phần Y phải là `(0, 0, 1)`.

**Ba hướng cần đặt tên riêng trong code:** `moveDirection` (ý định dịch chuyển), `facingDirection` (thân/visual hướng tới) và `aimDirection` (tia vũ khí/ngắm). Với một số game chúng trùng nhau, nhưng game có camera độc lập, strafe hoặc khóa mục tiêu cần chúng khác nhau.

## 3. Toán học: chiếu camera xuống mặt phẳng XZ

Giả sử input có dạng `(x, y)` từ cần trái hoặc WASD, với `x` là trái/phải và `y` là trước/sau. Ta cần hai vector cơ sở **nằm ngang**, gọi là `F` và `R`:

1. Lấy hướng nhìn `camera.forward`, **loại thành phần thẳng đứng** để tạo `F`.
2. Chuẩn hóa `F` để tốc độ không phụ thuộc độ nghiêng camera.
3. Tạo `R = up × F` bằng tích có hướng (cross product).
4. Tính `D = R × input.x + F × input.y`; giới hạn độ dài input trước để không chạy chéo nhanh hơn.

Với mặt đất có pháp tuyến `n = (0,1,0)`, phép chiếu lên mặt phẳng:

\[
\mathbf{f}_{p} = \mathbf{f} - (\mathbf{f}\cdot\mathbf{n})\mathbf{n},
\qquad
\mathbf{F}=\frac{\mathbf{f}_p}{\lVert\mathbf{f}_p\rVert}
\]

\[
\mathbf{R} = \mathbf{n}\times\mathbf{F},
\qquad
\mathbf{D}=x\mathbf{R}+y\mathbf{F}
\]

Ở đây `R` và `F` là hai vector đơn vị vuông góc nằm trên XZ; vì vậy với input đã giới hạn độ dài ≤ 1, `D` cũng có độ dài ≤ 1.

### Ví dụ tính tay

| Hướng camera nhìn ngang | Input | Hướng di chuyển world |
| --- | --- | --- |
| Camera về +Z | W `(0,1)` | `(0,0,1)` |
| Camera về +Z | D `(1,0)` | `(1,0,0)` |
| Camera về +X (yaw +90°) | W `(0,1)` | `(1,0,0)` |
| Camera về +X (yaw +90°) | D `(1,0)` | `(0,0,-1)` |
| Camera về +X | W+D, giới hạn độ dài | Gần `(0.707,0,-0.707)` |

Nếu tốc độ là **5 đơn vị/giây**, input W+D ở dòng cuối được giữ trong **2 giây**, quãng dịch chuyển lý tưởng là `(7.071, 0, -7.071)`, tổng độ dài bằng **10 đơn vị**, không phải 14,142.

### Trường hợp camera nhìn thẳng xuống

Khi `camera.forward` gần song song với `Vector3.up`/`Vector3.down`, độ dài của vector sau phép chiếu XZ gần bằng 0; phép chuẩn hóa sẽ không có hướng có nghĩa. Với camera top-down nhìn thẳng xuống, có thể lấy **hướng `camera.up` sau khi chiếu lên mặt đất**: đây thường là hướng lên phía trên màn hình. Nếu cả hai hướng đều không hợp lệ (camera bị cấu hình bất thường), trả về thất bại thay vì tạo NaN.

## 4. Đóng gói phép đổi hướng thành hàm có thể kiểm thử

Tạo **`CameraRelativeMath.cs`**:

~~~csharp
using UnityEngine;

public static class CameraRelativeMath
{
    // Input X/Y -> hướng trên mặt phẳng world XZ.
    public static bool TryMapToGround(
        Vector2 input,
        Vector3 cameraForward,
        Vector3 cameraUp,
        out Vector3 worldDirection)
    {
        worldDirection = Vector3.zero;

        Vector3 forward = Vector3.ProjectOnPlane(
            cameraForward, Vector3.up);

        // Nếu nhìn gần thẳng xuống, dùng phía trên màn hình.
        if (forward.sqrMagnitude < 0.000001f)
        {
            forward = Vector3.ProjectOnPlane(
                cameraUp, Vector3.up);
        }

        if (forward.sqrMagnitude < 0.000001f)
        {
            return false;
        }

        forward.Normalize();
        Vector3 right = Vector3.Cross(Vector3.up, forward);
        Vector2 limitedInput = Vector2.ClampMagnitude(input, 1f);

        worldDirection =
            right * limitedInput.x +
            forward * limitedInput.y;

        return true;
    }
}
~~~

Hàm không đọc Scene, `Time.deltaTime` hay Input System, vì vậy test được chỉ bằng các vector. Nó trả `true` và `worldDirection = Vector3.zero` nếu input bằng 0 nhưng cơ sở camera hợp lệ; đó là kết quả **“không có ý định di chuyển”**, không phải lỗi.

**Giả định:** camera hợp lệ, có trục up phù hợp, dữ liệu vector không chứa NaN/Infinity, gameplay dùng mặt phẳng **XZ với world-up**. Nếu nhân vật đi trên hành tinh tròn, leo tường hoặc dùng trọng lực tùy ý, cần thay `Vector3.up` bằng **pháp tuyến mặt phẳng di chuyển** và xác định lại camera up/hướng chuyển động theo bề mặt.

Không dùng `Vector3.Normalize` trực tiếp lên input `(0.2, 0.1)` của tay cầm vì nó sẽ biến input analog nhỏ thành chạy hết tốc độ. `ClampMagnitude(input, 1)` giữ độ lớn nhỏ hơn 1 và chỉ chặn phần vượt ngưỡng.

## 5. Xây character motor góc nhìn thứ ba

Đoạn mã dùng **CharacterController 3D**, thích hợp cho prototype nhân vật đi bộ điều khiển bằng script. Nó **không phải Rigidbody** và không tự áp dụng trọng lực; ta quản lý vận tốc đứng riêng. Không gắn thêm Rigidbody động để cùng điều khiển vị trí Player nếu chưa có kiến trúc phối hợp rõ ràng.

### 5.1. Chuẩn bị Input Actions

Ví dụ dùng **Unity Input System package**. Tạo `PlayerControls.inputactions` gồm Action Map `Gameplay`:

| Action | Type | Keyboard & Mouse | Gamepad |
| --- | --- | --- | --- |
| `Move` | Value / Vector2 | Composite 2D Vector với W/A/S/D | `<Gamepad>/leftStick` |
| `Look` | Value / Vector2 | `<Mouse>/delta` | `<Gamepad>/rightStick` |

Gắn `PlayerInput` trên Player prefab, chọn asset trên và **Default Action Map = Gameplay**. Các script sau đọc `playerInput.actions` của **player instance**, không gọi trực tiếp asset mặc định, giúp tránh nhầm input giữa nhiều player. Nếu dự án dùng Legacy Input Manager, thay lớp đọc input nhưng giữ nguyên `CameraRelativeMath` và công thức di chuyển.

### 5.2. CharacterController motor

Tạo file **`CameraRelativeCharacterMotor.cs`** trên root Player:

~~~csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(CharacterController))]
[RequireComponent(typeof(PlayerInput))]
public sealed class CameraRelativeCharacterMotor : MonoBehaviour
{
    [SerializeField] private Camera gameplayCamera;
    [SerializeField, Min(0f)] private float moveSpeed = 5f;
    [SerializeField, Min(0f)] private float turnDegreesPerSecond = 540f;
    [SerializeField] private float gravity = -20f;

    private CharacterController controller;
    private PlayerInput playerInput;
    private InputAction moveAction;
    private float verticalVelocity;

    private void Awake()
    {
        controller = GetComponent<CharacterController>();
        playerInput = GetComponent<PlayerInput>();
    }

    private void Start()
    {
        if (gameplayCamera == null)
        {
            gameplayCamera = Camera.main;
        }

        moveAction = playerInput.actions.FindAction(
            "Gameplay/Move", throwIfNotFound: false);

        if (gameplayCamera == null || moveAction == null)
        {
            Debug.LogError(
                "Thiếu camera hoặc Gameplay/Move.", this);
            enabled = false;
        }
    }

    private void Update()
    {
        float dt = Time.deltaTime;
        Vector2 input = moveAction.ReadValue<Vector2>();

        if (!CameraRelativeMath.TryMapToGround(
                input,
                gameplayCamera.transform.forward,
                gameplayCamera.transform.up,
                out Vector3 moveDirection))
        {
            return;
        }

        if (controller.isGrounded && verticalVelocity < 0f)
        {
            verticalVelocity = -2f;
        }

        verticalVelocity += gravity * dt;
        Vector3 displacement =
            (moveDirection * moveSpeed +
             Vector3.up * verticalVelocity) * dt;

        CollisionFlags flags = controller.Move(displacement);

        if ((flags & CollisionFlags.Below) != 0 &&
            verticalVelocity < 0f)
        {
            verticalVelocity = -2f;
        }

        if ((flags & CollisionFlags.Above) != 0 &&
            verticalVelocity > 0f)
        {
            verticalVelocity = 0f;
        }

        if (moveDirection.sqrMagnitude > 0.0001f)
        {
            Quaternion targetRotation =
                Quaternion.LookRotation(moveDirection, Vector3.up);

            transform.rotation = Quaternion.RotateTowards(
                transform.rotation,
                targetRotation,
                turnDegreesPerSecond * dt);
        }
    }
}
~~~

**Cách hoạt động:**

- `Move` được đọc thành Vector2, ánh xạ sang **hướng world XZ**. `moveSpeed` có đơn vị **đơn vị world/giây**; quãng di chuyển mỗi frame nhân `Time.deltaTime`.
- `CharacterController.Move` nhận **độ dời**, không phải vận tốc và **không tự áp dụng gravity**. `verticalVelocity` là thành phần do script duy trì.
- `CollisionFlags.Below`/`Above` giúp xử lý khi chạm nền hoặc trần. Giá trị `-2f` khi grounded là lực “giữ chạm đất” đơn giản của prototype, không phải mô phỏng vật lý chính xác.
- `Quaternion.LookRotation` đặt hướng **nhìn của nhân vật theo hướng đi**; `RotateTowards` giới hạn tốc độ quay theo **độ/giây**. Nhân vật không xoay khi input bằng 0.
- Vì CharacterController và camera dùng world space, cần chọn rõ nơi giữ Transform yaw khi Player prefab có mô hình/Animator con; ở một game có root điều khiển/visual riêng, nên xoay **visual root** thay vì toàn bộ collider khi thiết kế đòi hỏi.

**Cảnh báo:** Nếu GameObject Player có một script khác cũng gán `transform.position`/`rotation` mỗi frame (root motion animation, AI, network sync), hai hệ có thể ghi đè nhau. Hãy quy định **một nơi sở hữu chuyển động**. Ví dụ chưa có nhảy, dốc phức tạp, ledge, moving platform hay reconciliation mạng; thêm theo yêu cầu gameplay.

## 6. Camera orbit và cập nhật ở LateUpdate

Camera góc nhìn thứ ba cần thực hiện hai công việc khác nhau:

1. **Nhận Look** và cập nhật hai góc `yaw` (quay quanh world Y) và `pitch` (ngước/cúi).
2. **Theo dõi mục tiêu** và đặt camera ở vị trí cách mục tiêu một khoảng cố định, sau khi nhân vật đã được cập nhật vị trí.

Sử dụng `LateUpdate` cho bước đặt camera giúp giảm tình trạng camera nhìn thấy vị trí Player **của frame trước** khi motor đã dịch chuyển trong `Update`. Tuy nhiên, **thứ tự `Update` giữa các script khác nhau không mặc định cố định**: nếu motor cần biết chính xác yaw mới nhất trong cùng frame, hãy chia sẻ yaw từ một bộ điều phối chung hoặc quy định thứ tự chạy rõ ràng, thay vì giả định chỉ vì dùng `LateUpdate` là mọi input đã đồng bộ hoàn toàn.

Tạo **`ThirdPersonOrbitCamera.cs`** và gắn lên Camera:

~~~csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class ThirdPersonOrbitCamera : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField] private PlayerInput controlledPlayer;
    [SerializeField, Min(0.5f)] private float distance = 6f;
    [SerializeField] private float targetHeight = 1.5f;
    [SerializeField, Range(-45f, 80f)] private float pitch = 25f;
    [SerializeField] private float yaw;
    [SerializeField, Min(0f)] private float mouseDegreesPerUnit = 0.12f;
    [SerializeField, Min(0f)] private float padDegreesPerSecond = 150f;

    private InputAction lookAction;

    private void Start()
    {
        if (controlledPlayer != null)
        {
            lookAction = controlledPlayer.actions.FindAction(
                "Gameplay/Look", throwIfNotFound: false);
        }

        if (target == null || lookAction == null)
        {
            Debug.LogError(
                "Camera thiếu target hoặc Gameplay/Look.", this);
            enabled = false;
        }
    }

    private void Update()
    {
        Vector2 look = lookAction.ReadValue<Vector2>();
        bool fromMouse = lookAction.activeControl?.device is Mouse;

        // Mouse delta đã là độ dịch chuyển trong lần lấy mẫu.
        // Gamepad stick biểu diễn mức nghiêng: cần đổi sang độ/giây.
        float gain = fromMouse
            ? mouseDegreesPerUnit
            : padDegreesPerSecond * Time.deltaTime;

        yaw += look.x * gain;
        pitch = Mathf.Clamp(
            pitch - look.y * gain, -30f, 75f);
    }

    private void LateUpdate()
    {
        Vector3 focus = target.position + Vector3.up * targetHeight;
        Quaternion orbitRotation = Quaternion.Euler(pitch, yaw, 0f);

        Vector3 position = focus -
            orbitRotation * Vector3.forward * distance;

        transform.SetPositionAndRotation(position, orbitRotation);
    }
}
~~~

Ở `pitch = 25°`, camera nhìn xuống điểm mục tiêu; khi rê chuột lên (delta Y dương trong quy ước của Input System), `pitch` giảm và camera ngước lên. **Yaw của camera là độc lập với yaw của Player**: quay camera không làm nhân vật quay ngay nếu không có input Move. Khi bấm W sau đó, hướng di chuyển mới phụ thuộc yaw camera.

Đây là ví dụ camera **orbit tối giản**, chưa kiểm tra bức tường nằm giữa camera và Player. Trong game thật, thêm cơ chế **camera collision/occlusion** (cast từ điểm focus về vị trí camera mong muốn, rút ngắn khoảng cách khi gặp vật cản) và giảm chuyển động gắt khi mục tiêu đổi hướng. Lưu ý loại collider của Player khỏi layer dùng để kiểm tra cản camera, nếu không camera có thể bị kéo sát mục tiêu.

Nếu dùng **Cinemachine** hoặc hệ camera khác để theo dõi/orbit, không cần sao chép toàn bộ script camera trên. Điều quan trọng là motor nhận **hướng của đúng camera gameplay** và không giả định mọi camera đều có cùng cách điều khiển. Cơ chế camera phải được cấu hình đúng phiên bản package đang dùng.

## 7. Hướng nhìn, hướng chạy và hướng ngắm theo từng loại game

Không có một quy tắc “nhân vật luôn quay về `moveDirection`” áp dụng cho mọi game:

| Kiểu điều khiển | Hướng Move | Hướng Facing | Hướng Aim |
| --- | --- | --- | --- |
| **Third-person tự do** | Theo yaw camera, chiếu XZ. | Thường hướng chạy. | Camera forward/tia ngắm hoặc vũ khí, có thể có pitch. |
| **First-person** | Theo yaw body/camera, không lấy pitch để di chuyển trên đất. | Thân theo yaw góc nhìn. | Theo camera forward **cả pitch**. |
| **Top-down/isometric** | Theo “lên màn hình” trên mặt phẳng gameplay hoặc quy ước world. | Có thể theo Move hay chuột/địch. | Vector từ nhân vật tới mục tiêu trên mặt phẳng hoặc theo ray. |
| **Lock-on/strafe** | Theo camera-relative hoặc trục nhân vật. | Quay về mục tiêu khóa thay vì theo Move. | Hướng về mục tiêu, có giới hạn và kiểm tra che khuất. |
| **Side-scroller 2D** | Trục X/Y của mặt phẳng 2D, không mặc nhiên dùng XZ. | Hướng trái/phải bằng visual flip. | Theo hướng bắn của gameplay 2D. |

### 7.1. First-person: tách yaw và pitch

Với góc nhìn thứ nhất, một cấu trúc thông dụng:

~~~text
PlayerRoot (CharacterController) --> xoay yaw quanh trục Y
└── CameraPivot                  --> xoay pitch quanh local X
    └── MainCamera
~~~

Lúc này, hướng chạy ngang có thể lấy từ `PlayerRoot.forward/right`; PlayerRoot không nghiêng theo pitch của camera. Nếu người chơi nhìn lên trời, **W vẫn chạy trên mặt đất**, không bay lên.

~~~csharp
// Bên trong controller first-person đã có yaw/pitch và input move:
playerRoot.rotation = Quaternion.Euler(0f, yaw, 0f);
cameraPivot.localRotation = Quaternion.Euler(pitch, 0f, 0f);

Vector3 planarMove =
    playerRoot.right * moveInput.x +
    playerRoot.forward * moveInput.y;
~~~

Đoạn trên là **trích đoạn**; `playerRoot`, `cameraPivot`, `yaw`, `pitch` và `moveInput` do controller riêng cung cấp. Với chế độ này, dùng `Quaternion.LookRotation(moveDirection)` để xoay thân theo hướng chạy **sẽ sai** khi người chơi strafe ngang trong lúc nhìn thẳng.

### 7.2. Lock-on: chạy sang ngang nhưng luôn nhìn đối thủ

Thay mục tiêu quay từ hướng chạy bằng hướng trên mặt đất tới kẻ địch:

~~~csharp
Vector3 toEnemy = lockedTarget.position - playerRoot.position;
Vector3 flatToEnemy =
    Vector3.ProjectOnPlane(toEnemy, Vector3.up);

if (flatToEnemy.sqrMagnitude > 0.0001f)
{
    Quaternion faceEnemy = Quaternion.LookRotation(
        flatToEnemy.normalized, Vector3.up);

    playerRoot.rotation = Quaternion.RotateTowards(
        playerRoot.rotation,
        faceEnemy,
        turnDegreesPerSecond * Time.deltaTime);
}
~~~

Đoạn trên giả định `lockedTarget` hợp lệ và được gọi trong một controller có các tham chiếu tương ứng. **Move** có thể vẫn tính theo camera; **Facing** lại trỏ vào enemy. Khi enemy bị hủy hoặc Scene bị unload, xóa lock-on và trở lại chính sách quay thông thường.

### 7.3. Ngắm không phải cùng bài toán với đi trên mặt đất

Nếu game bắn súng dùng tâm màn hình để ngắm, tia hướng vào thế giới có thể dùng:

~~~csharp
Rect view = gameplayCamera.pixelRect;
Vector3 screenCenter =
    new Vector3(view.center.x, view.center.y, 0f);
Ray aimRay = gameplayCamera.ScreenPointToRay(screenCenter);
~~~

Để chọn điểm trúng, raycast vào Collider phù hợp. **Không chiếu aimRay xuống XZ** nếu người chơi cần ngắm một đối thủ trên cao: projection XZ dành cho chuyển động trên đất, còn aiming cần giữ pitch. Sử dụng `camera.pixelRect.center` thay cho `Screen.width / 2` khi có split-screen.

## 8. Cập nhật theo thời gian, độ mượt và thứ tự thực thi

Một Scene điển hình gồm:

~~~text
Input System
     |
     v
Update: cập nhật camera yaw/pitch và nhân vật
     |
     v
CharacterController.Move (độ dời theo deltaTime)
     |
     v
LateUpdate: camera theo vị trí nhân vật mới
     |
     v
Render
~~~

**`Update`** phù hợp điều khiển `CharacterController` theo frame; `Time.deltaTime` giúp vận tốc có đơn vị/giây. **`FixedUpdate`** thường dành cho di chuyển dựa trên `Rigidbody` và bước physics cố định. Không chuyển nguyên script CharacterController sang `FixedUpdate` chỉ vì nó có Collider: việc chọn vòng cập nhật phụ thuộc **API di chuyển** và mục tiêu đồng bộ.

Nếu dùng Rigidbody động làm nhân vật, cần chuyển input từ nhịp render sang physics step và điều khiển bằng API Rigidbody thích hợp; không đồng thời dùng `CharacterController.Move` trên cùng nhân vật để điều khiển hai bộ chuyển động khác nhau.

Để camera theo mượt mà mà ít thay đổi khi FPS khác nhau, có thể dùng `Vector3.SmoothDamp` với `smoothTime`, hoặc hệ số nội suy theo hàm mũ:

~~~csharp
float alpha = 1f - Mathf.Exp(-followSharpness * Time.deltaTime);
currentFocus = Vector3.Lerp(currentFocus, desiredFocus, alpha);
~~~

Các biến trong trích đoạn này thuộc **camera rig**, với `followSharpness > 0` tính bằng 1/giây. Đây là **làm mượt vị trí focus**, không phải cách thay thế phép ánh xạ Move. Khi thêm smoothing, xử lý teleport/respawn bằng cách snap ngay tới vị trí mới, tránh camera bay qua toàn bản đồ.

### Lưu ý không thể bỏ qua

- **Camera pitch:** luôn loại Y khỏi hướng đi trên XZ, nhưng không loại pitch khỏi tia aim.
- **Camera roll:** phép toán ví dụ tạo trục right trên mặt phẳng world-up; đây là chính sách phù hợp game không dùng roll để điều khiển. Game xoay cả thế giới cần thiết kế hệ trục khác.
- **Sườn dốc:** hướng Move trên XZ có thể phải được chiếu thêm lên mặt phẳng pháp tuyến nền nếu nhân vật/physics cần di chuyển dọc bề mặt; cần kiểm soát độ dốc cho phép và ma sát.
- **Input analog:** `ClampMagnitude` giữ cường độ stick nhỏ hơn 1; `Normalize` mọi vector sẽ làm mất độ nhạy di chuyển chậm.
- **Camera nhiều người chơi:** mỗi Player prefab phải dùng camera của player đó; `Camera.main` chỉ nên là fallback cho Scene một người chơi.
- **Animation:** tham số Animator như `Speed`/`StrafeX` phải được suy từ vector thực hoặc input theo hệ tọa độ phù hợp. Với root motion, cần xác định Animator hay motor sở hữu độ dời cuối cùng.
- **Hiệu năng:** cache action/camera, không tạo mới InputAction hoặc tìm GameObject theo tên trong mỗi `Update`; đo camera raycast, animation và CPU frame time trên thiết bị đích.

## 9. Kiểm thử toán học bằng EditMode

Kiểm thử tách phần toán học khỏi Scene giúp phát hiện lỗi đảo trục camera, tốc độ chéo và ngoại lệ top-down. Tạo **`CameraRelativeMathTests.cs`** trong test assembly EditMode dùng Unity Test Framework/NUnit:

~~~csharp
using NUnit.Framework;
using UnityEngine;

public sealed class CameraRelativeMathTests
{
    [Test]
    public void PitchedCamera_WMovesOnGroundNotDownhill()
    {
        bool valid = CameraRelativeMath.TryMapToGround(
            Vector2.up,
            new Vector3(0f, -0.6f, 0.8f),
            Vector3.up,
            out Vector3 direction);

        Assert.IsTrue(valid);
        Assert.That(direction.x, Is.EqualTo(0f).Within(0.0001f));
        Assert.That(direction.y, Is.EqualTo(0f).Within(0.0001f));
        Assert.That(direction.z, Is.EqualTo(1f).Within(0.0001f));
    }

    [Test]
    public void CameraYaw90_WAndDMapToXAndMinusZ()
    {
        Vector3 cameraForward = Vector3.right;
        Vector3 cameraUp = Vector3.up;

        Assert.IsTrue(CameraRelativeMath.TryMapToGround(
            Vector2.up, cameraForward, cameraUp,
            out Vector3 forwardMove));

        Assert.IsTrue(CameraRelativeMath.TryMapToGround(
            Vector2.right, cameraForward, cameraUp,
            out Vector3 rightMove));

        Assert.That(forwardMove.x,
            Is.EqualTo(1f).Within(0.0001f));
        Assert.That(rightMove.z,
            Is.EqualTo(-1f).Within(0.0001f));
    }

    [Test]
    public void DiagonalStick_DoesNotExceedOne()
    {
        CameraRelativeMath.TryMapToGround(
            new Vector2(1f, 1f),
            Vector3.forward, Vector3.up,
            out Vector3 direction);

        Assert.That(direction.magnitude,
            Is.EqualTo(1f).Within(0.0001f));
    }

    [Test]
    public void LookingStraightDown_UsesCameraUp()
    {
        bool valid = CameraRelativeMath.TryMapToGround(
            Vector2.up, Vector3.down, Vector3.forward,
            out Vector3 direction);

        Assert.IsTrue(valid);
        Assert.That(direction.z,
            Is.EqualTo(1f).Within(0.0001f));
        Assert.That(direction.y,
            Is.EqualTo(0f).Within(0.0001f));
    }
}
~~~

Các test này xác nhận **phép biến đổi hướng**, không tự xác minh `CharacterController.Move`, Collider, Action Map hay camera theo mục tiêu. Với PlayMode, nên thử movement 30/60/120 FPS (đo vận tốc theo thời gian), collider/dốc, camera va tường, teleport và UI/camera của nhiều player.

## 10. Bài thực hành: xoay camera nhưng vẫn điều khiển đúng hướng

### Thiết lập

1. Tạo Scene 3D với Plane đặt ở world Y = 0 và một số Cube làm mốc hướng +X/+Z. Gắn Collider trên Plane.
2. Tạo `Player` từ Capsule hoặc prefab nhân vật, thêm `CharacterController` và `PlayerInput`. Không thêm Rigidbody Dynamic cho cùng motor mẫu.
3. Gắn `CameraRelativeCharacterMotor`, cấu hình `moveSpeed = 5`, `turnDegreesPerSecond = 540`, `gravity = -20`; kéo đúng gameplay camera vào trường camera.
4. Tạo Input Actions `Gameplay/Move`, `Gameplay/Look` như mục 5; thử cả keyboard/mouse và gamepad nếu có.
5. Gắn `ThirdPersonOrbitCamera` vào Camera, chọn `target = Player` và `controlledPlayer = PlayerInput`, khoảng cách 6, chiều cao focus 1,5; để camera có thể nhìn và xoay quanh Player.
6. Trước khi thử, dùng màu hoặc Gizmos đánh dấu trục +X/+Z trong Scene để dễ xác định hướng thực.

### Thí nghiệm

| Lượt | Tác vụ | Dự đoán trước khi Play |
| --- | --- | --- |
| A | Camera yaw 0°, pitch 25°; giữ W | Nhân vật đi theo +Z hay đi chéo xuống đất? |
| B | Camera yaw +90°, giữ W | Nhân vật đi theo +X hay +Z? |
| C | Camera yaw +90°, giữ D | Nhân vật đi theo trục nào? |
| D | Camera yaw +90°, giữ W+D | Nhân vật có nhanh hơn khi chỉ giữ W không? |
| E | Camera xoay 90° khi nhân vật đứng yên | Thân nhân vật có cần quay theo ngay không? |
| F | Đổi từ free movement sang lock-on đối thủ | Facing có còn bắt buộc trùng Move không? |
| G | Camera nhìn gần thẳng xuống mặt đất | Vì sao cần fallback từ `camera.up`? |
| H | Tạo hai camera split-screen | Vì sao mỗi Player phải giữ camera riêng? |

**Đáp án tự đối chiếu:**

- **A:** camera.forward có thành phần hướng xuống, nhưng hàm `TryMapToGround` loại bỏ Y nên W cho hướng **+Z**.
- **B:** W cho hướng **+X** vì camera yaw +90°.
- **C:** D cho hướng **-Z** (trục screen-right của camera nhìn +X).
- **D:** input chéo được giới hạn về độ dài 1 nên **tốc độ tối đa vẫn là 5 đơn vị/giây**. Trong 2 giây, độ dời xấp xỉ `(+7.071, 0, -7.071)`, bỏ qua va chạm và sai số.
- **E:** trong chế độ camera tự do, chỉ camera quay; nhân vật đứng yên có thể giữ facing trước đó. Nếu game yêu cầu bám camera yaw, phải thêm chính sách riêng.
- **F:** khi lock-on, Facing quay về địch còn Move có thể là bước ngang/chạy vòng quanh. Hai hướng khác nhau là hành vi đúng.
- **G:** phép chiếu `camera.forward` xuống XZ gần bằng 0; dùng `camera.up` chiếu XZ giữ hướng “phía trên màn hình”.
- **H:** hướng input phải tương ứng với **camera của player đang điều khiển**, không phải một `Camera.main` toàn cục.

### Kiểm tra chất lượng

Chạy các test `CameraRelativeMathTests`. Trong Play Mode, bật Gizmos, theo dõi `Player.transform.forward` và vector world Move; thử camera nghiêng nhiều góc, chuyển camera nhanh, thả toàn bộ input rồi giữ gamepad ở mức 0,2. **Input 0,2 phải di chuyển chậm hơn input 1**, không bị chuẩn hóa thành full speed. Với nền có dốc hoặc vật cản, ghi lại sự khác biệt giữa hướng yêu cầu và độ dời thực tế do `CharacterController` xử lý collision.

## 11. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| W khiến nhân vật đi xuống đất khi camera cúi | Dùng nguyên `camera.forward` kể cả Y. | Chiếu xuống XZ rồi chuẩn hóa. |
| Camera cúi sâu làm nhân vật chạy chậm | Chỉ xóa Y nhưng **không chuẩn hóa** vector phẳng. | `Vector3.ProjectOnPlane` + `Normalize`. |
| Đi chéo nhanh hơn đi thẳng | Cộng W+D tạo input dài √2. | `Vector2.ClampMagnitude(input, 1f)`. |
| Analog hơi nghiêng đã chạy full speed | Normalize toàn bộ input sau khi đọc. | Chỉ clamp khi vượt 1, giữ cường độ analog. |
| Nhìn gần thẳng xuống làm vector chạy bằng 0 | Hướng camera chiếu xuống XZ bị suy biến. | Fallback dùng `camera.up` đã chiếu. |
| Nhân vật xoay chậm/nhanh theo FPS | Đặt góc quay cố định mỗi frame. | `RotateTowards` với `degreesPerSecond * deltaTime`. |
| Camera giật theo Player | Camera cập nhật trước di chuyển hoặc khác nhịp physics/render. | Theo dõi ở `LateUpdate`, cân nhắc interpolation/smoothing. |
| Camera đâm xuyên tường | Orbit không kiểm tra cản trở. | Cast từ focus về vị trí camera mong muốn, xử lý layer và clipping. |
| Strafe làm thân quay sang hướng chạy | Dùng chính sách free movement trong chế độ lock-on/FPS. | Tách `facingDirection` và `moveDirection`. |
| Cùng một nút đi khác hướng ở hai người chơi | Hai Player tham chiếu cùng camera sai. | Cấp camera riêng theo player/viewport. |
| Nhân vật bị kéo lung tung khi kết hợp motor và animation | CharacterController, Animator root motion hoặc networking cùng sở hữu Transform. | Chọn hệ sở hữu dịch chuyển và quy trình đồng bộ rõ. |
| Ngắm mục tiêu trên cao bị sai | Chiếu tia aim xuống XZ như hướng Move. | Aim dùng ray có pitch; chỉ Move phẳng hóa khi cần. |

## Ghi nhớ

**Hướng camera để quan sát không đồng nghĩa hướng nhân vật phải di chuyển hay quay mặt.** Trong game 3D chạy trên đất, dùng `camera.forward` chiếu xuống XZ, tạo vector right bằng tích có hướng và kết hợp input Vector2 đã giới hạn độ dài. Nhân `speed * Time.deltaTime` để tính độ dời, xoay nhân vật theo `facingDirection` của chế độ hiện hành và cập nhật camera follow sau chuyển động ở `LateUpdate`. Với first-person, tách body yaw/camera pitch; với lock-on, tách facing khỏi move; với aiming, giữ hướng ray có pitch. Luôn kiểm thử góc camera cực trị, input analog, nhiều player và hiệu năng trên thiết bị đích.
