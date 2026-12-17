# Phát triển prototype 3D có nhân vật, camera và animation trong Unity

## 1. Bài toán tổng hợp: dựng một vòng chơi hoàn chỉnh

Bạn đang phát triển **Beacon Run 3D**, một prototype góc nhìn thứ ba trong **Unity 6**. Người chơi điều khiển nhân vật vượt chướng ngại vật nhỏ, nhặt **3 beacon** và chạm **cổng thoát** để hoàn thành màn. Camera theo sau và xoay quanh nhân vật; Animator chuyển mượt giữa **Idle → Walk/Run → Jump/Fall → Land** dựa trên trạng thái vận động, không chỉ bấm một phím rồi phát clip tùy ý.

Đây là bài thực hành tổng hợp trong module **GAME_UNITY**, nơi người học kết hợp scene, GameObject/prefab, C# và MonoBehaviour, vật lý/collision, hình ảnh, UI, âm thanh đơn giản, tổ chức asset và đo hiệu năng trên thiết bị đích. Đích đến không phải một demo animation riêng lẻ: một bản **Player build** phải cho phép bắt đầu, di chuyển, nhìn quanh, nhảy, nhặt vật phẩm, chiến thắng và chơi lại.

**Đầu ra mong đợi:** một scene `PrototypeArena3D.unity` có cấu hình đầu vào, Player prefab với CharacterController/Animator, camera orbit, sân với collider và trigger, HUD đếm beacon, cổng có điều kiện mở, quy trình respawn khi rơi và nút Restart. Nếu chưa có bộ animation đã được cấp quyền sử dụng, có thể dùng những clip tự tạo hoặc asset hợp lệ theo giấy phép; prototype không phụ thuộc một nhân vật thương mại cụ thể.

### Mục tiêu sau bài

1. Chia prototype thành các hệ **Input → Movement → Camera → Animator → Gameplay/Triggers → UI** có trách nhiệm tách biệt.
2. Thiết lập **Input System** cho bàn phím/chuột và gamepad bằng `InputActionReference`.
3. Viết **CharacterController** chạy theo hướng camera, có trọng lực, nhảy và xoay nhân vật theo hướng di chuyển.
4. Xây camera góc nhìn thứ ba với yaw/pitch, giới hạn góc, theo mượt và xử lý vật cản.
5. Cấu hình Animator Controller với **Blend Tree**, trạng thái trên không và tham số đồng nhất với tốc độ thực.
6. Kết nối prefab vật phẩm, trigger cổng, HUD, respawn, thắng và restart thành một vòng chơi có thể kiểm thử.
7. Chạy **PlayMode/Player** và kiểm các ca trọng yếu: input/animation ở khung hình thấp, camera bị che, collider, trigger gọi trùng và UI sau chiến thắng.
8. Biết giới hạn của prototype và bước tiếp theo nếu nâng thành game phát hành cho desktop/mobile.

**Phiên bản/phạm vi:** Unity 6 (các nhánh 6000.x) với package **Input System** tương thích phiên bản Editor; script demo dùng các API `CharacterController.Move`, `Animator.SetFloat/SetBool`, `Physics.SphereCast` và `InputActionReference`. Mã ví dụ dùng **built-in MonoBehaviour/CharacterController**, không yêu cầu Cinemachine, Addressables hay hệ networking. Unity Editor và module build tương ứng cần được cài khi thực hành.

## 2. Tiêu chí nghiệm thu: “chạy được” phải quan sát được

| ID | Luồng | Kết quả cần thấy | Minh chứng |
| --- | --- | --- | --- |
| A01 | Nhấn WASD hoặc stick trái | Nhân vật đi theo hướng camera trên mặt XZ | Video ở 0°, 90° và 180° yaw |
| A02 | Nhấn Sprint | Chạy nhanh hơn Walk, Animator tăng `Speed` | Game view + Inspector Animator |
| A03 | Nhấn Jump trên đất | Nhảy một lần, có quỹ đạo lên/rơi và trạng thái Airborne | Video + giá trị `Grounded/VerticalSpeed` |
| A04 | Giữ Jump khi đang bay | Không nhảy vô hạn giữa không trung | Thử ở Player |
| A05 | Xoay camera quanh vật cản | Camera theo nhân vật, không xuyên tường rõ rệt | Thử hành lang/cột |
| A06 | Nhặt đủ 3 beacon | HUD từ 0/3 lên 3/3, không đếm trùng khi quay lại | UI + Console |
| A07 | Vào cổng khi chưa đủ | Không thắng, UI nhắc số lượng còn thiếu | Video |
| A08 | Vào cổng khi đủ | Win Panel hiện; nhân vật ngừng nhận input, chuột dùng được | UI + video |
| A09 | Rơi khỏi sân | Teleport về spawn, không còn vận tốc rơi tích lũy | Video nhiều lần |
| A10 | Nhấn Restart | Scene trở về trạng thái ban đầu, beacon được phục hồi | PlayMode và Player |
| A11 | Chạy bản Player | Không có compile/runtime exception và UI vẫn thao tác được | Build log + Player log |
| A12 | Đo trên thiết bị đích | Không có hitch rõ khi nhặt vật phẩm/chuyển trạng thái | Profiler và quan sát |

**Định nghĩa MVP:** một scene, một Player, đúng ba beacon, một cổng, một địa hình với 1–2 chướng ngại vật, camera orbit và ba nhóm animation chính. Hệ save, multiplayer, inventory phức tạp, AI và content streaming **không nằm trong phạm vi**; không mở rộng thêm tính năng trước khi có A01–A12.

### 2.1. Kế hoạch thực hiện

| Giai đoạn | Việc cần hoàn thành | Exit criterion |
| --- | --- | --- |
| **Blockout** | Scene, collider, scale, spawn, đường chạy | Có thể đi tới portal bằng capsule |
| **Controls** | Input actions, movement và jump | A01–A04 PASS không animation |
| **Camera** | Orbit/occlusion, input mouse/gamepad | A05 PASS, không tự xoay loạn |
| **Animation** | Humanoid model, Animator, Blend Tree, Airborne | Đúng state khi Idle/Run/Jump/Fall |
| **Gameplay** | Beacon triggers, portal, HUD, win, restart | A06–A10 PASS |
| **Verify** | PlayMode, Player build, device/profiling | A11–A12 PASS |

Đây là **thứ tự giảm rủi ro**: trước hết xác minh gameplay capsule hoạt động, sau đó mới gắn model/Animator để tránh nhầm lỗi Root Motion với lỗi CharacterController.

## 3. Kiến trúc scene, prefab và luồng dữ liệu

### 3.1. Cấu trúc scene đề xuất

```text
Assets/
├── Scenes/
│   └── PrototypeArena3D.unity
├── Prefabs/
│   ├── Player/PFB_Player3D.prefab
│   └── Interactables/
│       ├── PFB_Beacon.prefab
│       └── PFB_GoalPortal.prefab
├── Input/PrototypeControls.inputactions
├── Animations/
│   ├── AC_Player.controller
│   ├── Idle.anim, Walk.anim, Run.anim
│   └── Jump.anim, Fall.anim
├── Scripts/
│   ├── ThirdPersonMotor3D.cs
│   ├── OrbitFollowCamera3D.cs
│   ├── BeaconPickup3D.cs
│   ├── GoalPortal3D.cs
│   └── PrototypeGameFlow.cs
└── UI/PrototypeHUD.prefab (tùy chọn)

PrototypeArena3D
├── Environment
│   ├── Ground    (MeshRenderer + Collider)
│   ├── Platform_A (Collider)
│   ├── Steps      (Collider)
│   ├── Wall       (Collider, layer CameraBlocker)
│   └── GoalArea
├── SpawnPoint (Transform)
├── PFB_Player3D
│   ├── CharacterController + ThirdPersonMotor3D
│   └── CharacterModel
│       └── SkinnedMeshRenderer + Animator
├── Main Camera + OrbitFollowCamera3D
├── PFB_Beacon_01 / 02 / 03 (trigger)
├── PFB_GoalPortal (trigger)
├── GameFlow (PrototypeGameFlow)
├── EventSystem (InputSystemUIInputModule)
└── Canvas
    ├── HUD_Count (TMP_Text)
    ├── HUD_Message (TMP_Text)
    └── WinPanel (Text + Restart Button)
```

**Một owner cho mỗi trách nhiệm**:

| Thành phần | Trách nhiệm | Không nên làm |
| --- | --- | --- |
| `ThirdPersonMotor3D` | Đọc Move/Jump/Sprint, CharacterController.Move, tham số Animator | Tự quyết định thắng/thua/đếm beacon |
| `OrbitFollowCamera3D` | Đọc Look, tính camera yaw/pitch/vật cản | Tự dịch chuyển Player |
| `BeaconPickup3D` | Phát hiện Player đi qua beacon và báo GameFlow một lần | Tự sửa HUD toàn cục |
| `GoalPortal3D` | Phát hiện Player vào vùng đích | Tự reload scene hoặc reset beacon |
| `PrototypeGameFlow` | Tiến độ, thông báo, chiến thắng, respawn và restart | Áp gravity hoặc sửa Animator state |

Sơ đồ tổng hợp:

```text
 Input System ─┬─ Move/Jump/Sprint ─► Player Motor ─► CharacterController
               │                            │
               └─ Look ─► Orbit Camera ◄────┘ Player target
                                 │
 Player Motor ─► Animator parameters ─► BlendTree / Jump / Fall
                                 │
 Player enters Beacon triggers ─► GameFlow count ─► HUD
 Player enters Goal trigger ─────► GameFlow.TryComplete()
                                 ├─ not enough ─► HUD message
                                 └─ enough ─► Win UI / stop control / Restart
```

### 3.2. Quy ước đơn vị/không gian

- **+Y là hướng lên**, mặt đất đặt gần `y=0`.
- Nhân vật chạy trên **XZ**, không đi theo pitch của camera khi nhìn lên/xuống.
- `CharacterController.Move` nhận **quãng dời mét/đơn vị Unity trong frame**, không phải tốc độ theo giây.
- Vận tốc ngang là `units/second`, trọng lực là `units/second²`, nên phải nhân `Time.deltaTime` khi tích phân.
- Animator root motion **tắt**, tránh vừa script vừa animation dịch chuyển root.
- Camera dùng tọa độ **world space** của Player và không được parent làm con của Player nếu đã có follow script.

## 4. Thiết lập project, sân và Input System

### 4.1. Project, package và Build

1. Tạo project **3D URP** hoặc template 3D thông thường. URP cho quy trình ánh sáng/material phù hợp nhưng gameplay không phụ thuộc URP; nếu dùng Built-in Render Pipeline, giữ shader đúng pipeline đó.
2. Vào **Window → Package Manager**, cài **Input System**; nếu Unity yêu cầu chọn active input handling, dùng **Input System Package (New)** hoặc **Both** và cho Editor khởi động lại.
3. Cài/import **TextMeshPro Essential Resources** nếu project chưa có, chuẩn bị Canvas với `TextMeshProUGUI`.
4. Tạo scene `PrototypeArena3D.unity`; thêm vào **File → Build Profiles → Scene List** (trong Unity 6; với giao diện cũ là Scenes in Build). Đặt active/Enabled.
5. Tạo folder rõ trách nhiệm, tránh đặt scripts runtime trong `Assets/Editor` vì UnityEditor không tồn tại trên Player.
6. Với mọi platform, chuẩn bị build profile riêng; prototype desktop được kiểm trước, sau đó mới bổ sung touch UI/mobile.

### 4.2. Blockout nhanh

| GameObject | Gợi ý scale/position (giả định) | Collider |
| --- | --- | --- |
| Ground Cube | `(16,0.5,16)` tại `(0,-0.25,0)` | BoxCollider |
| Platform_A | `(3,0.5,3)` tại `(3,0.3,4)` | BoxCollider |
| Wall | `(1,3,4)` tại `(-2,1.5,3)` | BoxCollider; layer `CameraBlocker` |
| SpawnPoint | `(0,0,0)`, quay hướng +Z | Transform only |
| Beacon 1/2/3 | Tâm lần lượt `(2,0.7,1)`, `(4,0.7,5)`, `(-3,0.7,2)` | SphereCollider trigger |
| GoalPortal | `(0,1,7)` | BoxCollider trigger, đủ rộng cho capsule |

Đây là tọa độ **để bắt đầu**, cần điều chỉnh để Player có đường tới tất cả điểm. Các beacon có thể bay lơ lửng nhưng trigger phải giao với capsule. Vùng rơi nằm ngoài khối Ground; ví dụ `y<-5` để teleport về SpawnPoint. Thay đổi scene geometry **không** đòi sửa gameplay code nếu các reference vẫn hợp lệ.

### 4.3. Player prefab và CharacterController

Tạo root `Player` tại `SpawnPoint`, gắn `CharacterController`, **không** gắn thêm Rigidbody động làm nguồn điều khiển cùng lúc. Tham số khởi điểm cho capsule cao khoảng 1,8 units:

| Thuộc tính | Giá trị lab | Lý do |
| --- | ---: | --- |
| Height | **1,8** | Vừa nhân vật |
| Radius | **0,35** | Vừa lối đi |
| Center | `(0,0.9,0)` | Chân capsule gần y=0 |
| Slope Limit | **45°** | Để thử đường dốc vừa phải |
| Step Offset | **0,30** | Bước lên bậc thấp |
| Skin Width | **0,05** | Tránh jitter do capsule quá sát |
| Min Move Distance | **0** | Không loại bỏ chuyển động rất nhỏ |

Các giá trị là **điểm xuất phát**, không phải preset duy nhất đúng. Nếu capsule chìm/treo, kiểm **root pivot/mesh child offsets** trước khi giảm gravity hoặc nâng collider tùy tiện. Tránh scale không đều trên root có CharacterController; có thể scale mesh ở child thay vì root.

### 4.4. Tạo `PrototypeControls.inputactions`

Tạo **Action Map `Gameplay`** như sau, đặt binding bằng Input Actions Editor:

| Action | Type / Control | Keyboard & Mouse | Gamepad |
| --- | --- | --- | --- |
| `Move` | Value / Vector2 | 2D Vector composite: WASD | `<Gamepad>/leftStick` |
| `Look` | Value / Vector2 | `<Mouse>/delta` | `<Gamepad>/rightStick` |
| `Jump` | Button | `<Keyboard>/space` | `<Gamepad>/buttonSouth` |
| `Sprint` | Button | `<Keyboard>/leftShift` | `<Gamepad>/leftStickPress` |

Trong Inspector của Player Motor, kéo các **InputActionReference** tương ứng Move/Jump/Sprint; trong Camera kéo reference Look. Bản mẫu **tự gọi `Enable/Disable` cho từng action** khi component bật/tắt; **không** đặt thêm `PlayerInput` cũng tự quản lý/copy cùng action asset để tránh khó xác định ai có quyền sở hữu action. Khi chuyển sang `PlayerInput` nhiều người chơi, tổ chức lại vòng đời input/action maps theo từng player và thiết bị.

**Mouse delta khác gamepad stick:** mouse báo **quãng dịch chuyển chuột trong frame**; gamepad trả hướng/tốc độ điều khiển tương đối ổn định. Nếu nhân cả hai bằng `Time.deltaTime`, tốc độ xoay chuột sẽ lệch với FPS. Script camera sẽ phân biệt `Mouse` với stick và dùng thang đo tương ứng.

Đối với **mobile touch**, binding mouse/gamepad chưa tạo on-screen joystick. Nếu muốn port mobile, thêm **On-Screen Stick/Button**, canvas safe area và kiểm thao tác cảm ứng; đừng tuyên bố hỗ trợ touch chỉ vì đã build Android.

## 5. Công thức di chuyển, trọng lực và nhảy

### 5.1. Di chuyển theo hướng camera

Gọi `m=(u,v)` là vector từ action Move. Lấy `F` và `R` là forward/right của camera đã bỏ thành phần Y:

\[
F=\operatorname{normalize}(\operatorname{project}_{XZ}(camera.forward)),\quad
R=\operatorname{normalize}(\operatorname{project}_{XZ}(camera.right)).
\]

Hướng đi:

\[
D=\operatorname{ClampMagnitude}(uR+vF,1),\qquad
\Delta p_{XZ}=D\cdot speed\cdot\Delta t.
\]

Như vậy nhấn **W** đi về phía camera đang nhìn trên mặt phẳng; nếu camera yaw 90°, W có thể đưa Player sang phải trên trục thế giới. Giới hạn magnitude ≤1 để **đi chéo không nhanh hơn đi thẳng**. Không dùng `camera.forward` nguyên gốc (bao gồm Y) làm vận tốc chạy: khi ngước camera lên, nhân vật có thể bay hoặc lao xuống.

### 5.2. Nhảy có chiều cao đặt trước

Với gia tốc trọng trường `g<0` và chiều cao nhảy mong muốn `h>0`:

\[
v_{y,0}=\sqrt{-2gh},\qquad
v_y(t+\Delta t)=v_y(t)+g\Delta t,\qquad
\Delta y \approx v_y\Delta t.
\]

Ví dụ `g=-24 units/s²` và `h=1,4 units`, vận tốc ban đầu:

\[
v_{y,0}=\sqrt{2\cdot24\cdot1,4}=\sqrt{67,2}\approx 8,20\ \text{units/s}.
\]

Thời gian đi lên trong mô hình liên tục `t_\mathrm{apex}=v_{y,0}/24≈0,342 s`. Thời gian toàn cú nhảy khi đáp cùng độ cao khoảng **0,683 s**; trong Unity có phân bước thời gian/collision/slope nên số thực tế sai khác đôi chút.

**Lưu ý Unity API:** `CharacterController.Move` **không tự áp trọng lực** và trả `CollisionFlags`. `CharacterController.isGrounded` phản ánh **lần Move gần nhất**, vì vậy dùng giá trị grounded cũ để cho nhảy ở đầu `Update`, rồi cập nhật grounded mới từ `CollisionFlags.Below` sau khi gọi Move đúng **một lần**. `SimpleMove` tự áp trọng lực nhưng không dùng chung với công thức nhảy của workshop.

## 6. Code 1 — ThirdPersonMotor3D

Tạo `Assets/Scripts/ThirdPersonMotor3D.cs`. Đây là **nguồn duy nhất dịch chuyển Player**, kết nối ba hệ: Input System, CharacterController và Animator.

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(CharacterController))]
public sealed class ThirdPersonMotor3D : MonoBehaviour
{
    [Header("References")]
    [SerializeField] private Transform _cameraTransform;
    [SerializeField] private Animator _animator;
    [SerializeField] private InputActionReference _move;
    [SerializeField] private InputActionReference _jump;
    [SerializeField] private InputActionReference _sprint;

    [Header("Locomotion in world units/second")]
    [SerializeField, Min(0.1f)] private float _walkSpeed = 3f;
    [SerializeField, Min(0.1f)] private float _runSpeed = 6f;
    [SerializeField, Min(0.1f)] private float _turnSharpness = 12f;
    [SerializeField, Min(0.1f)] private float _jumpHeight = 1.4f;
    [SerializeField] private float _gravity = -24f;

    private CharacterController _controller;
    private float _verticalSpeed;
    private bool _canControl = true;
    private bool _grounded;

    private static readonly int SpeedId =
        Animator.StringToHash("Speed");
    private static readonly int GroundedId =
        Animator.StringToHash("Grounded");
    private static readonly int VerticalSpeedId =
        Animator.StringToHash("VerticalSpeed");

    private void Awake()
    {
        _controller = GetComponent<CharacterController>();
        if (_cameraTransform == null || _animator == null ||
            _move == null || _jump == null || _sprint == null)
        {
            Debug.LogError(
                "[Player] Chưa gán Camera/Animator/Input Actions.", this);
            enabled = false;
            return;
        }
        if (_gravity >= 0f)
        {
            Debug.LogError(
                "[Player] Gravity phải là số âm.", this);
            enabled = false;
        }
    }

    private void OnEnable()
    {
        if (_move != null && _move.action != null)
            _move.action.Enable();
        if (_jump != null && _jump.action != null)
            _jump.action.Enable();
        if (_sprint != null && _sprint.action != null)
            _sprint.action.Enable();
    }

    private void OnDisable()
    {
        if (_move != null && _move.action != null)
            _move.action.Disable();
        if (_jump != null && _jump.action != null)
            _jump.action.Disable();
        if (_sprint != null && _sprint.action != null)
            _sprint.action.Disable();
    }

    private void Update()
    {
        if (!_canControl)
        {
            _animator.SetFloat(
                SpeedId, 0f, 0.1f, Time.deltaTime);
            return;
        }

        Vector2 input = _move.action.ReadValue<Vector2>();
        input = Vector2.ClampMagnitude(input, 1f);

        Vector3 forward = Vector3.ProjectOnPlane(
            _cameraTransform.forward, Vector3.up).normalized;
        Vector3 right = Vector3.ProjectOnPlane(
            _cameraTransform.right, Vector3.up).normalized;
        Vector3 direction = Vector3.ClampMagnitude(
            right * input.x + forward * input.y, 1f);

        bool sprint = _sprint.action.IsPressed();
        float speed = sprint ? _runSpeed : _walkSpeed;

        if (direction.sqrMagnitude > 0.0001f)
        {
            Quaternion facing = Quaternion.LookRotation(
                direction, Vector3.up);
            float turnWeight =
                1f - Mathf.Exp(-_turnSharpness * Time.deltaTime);
            transform.rotation = Quaternion.Slerp(
                transform.rotation, facing, turnWeight);
        }

        // isGrounded mô tả lần CharacterController.Move trước.
        bool wasGrounded = _controller.isGrounded;
        if (wasGrounded && _verticalSpeed < 0f)
            _verticalSpeed = -2f; // giữ capsule áp sát mặt đất

        if (wasGrounded && _jump.action.WasPressedThisFrame())
            _verticalSpeed =
                Mathf.Sqrt(_jumpHeight * -2f * _gravity);

        _verticalSpeed += _gravity * Time.deltaTime;

        // MỘT Move mỗi Update, bao gồm ngang và dọc.
        Vector3 displacement =
            direction * (speed * Time.deltaTime) +
            Vector3.up * (_verticalSpeed * Time.deltaTime);
        CollisionFlags flags = _controller.Move(displacement);

        _grounded = (flags & CollisionFlags.Below) != 0;
        bool hitCeiling = (flags & CollisionFlags.Above) != 0;
        if (hitCeiling && _verticalSpeed > 0f)
            _verticalSpeed = 0f;
        if (_grounded && _verticalSpeed < 0f)
            _verticalSpeed = -2f;

        float normalizedSpeed = direction.magnitude *
            (sprint ? 1f : _walkSpeed / _runSpeed);
        _animator.SetFloat(
            SpeedId, Mathf.Clamp01(normalizedSpeed),
            0.12f, Time.deltaTime);
        _animator.SetBool(GroundedId, _grounded);
        _animator.SetFloat(VerticalSpeedId, _verticalSpeed);
    }

    public void SetControlEnabled(bool value)
    {
        _canControl = value;
        if (!value)
            _animator.SetFloat(SpeedId, 0f);
    }

    // Dùng khi rơi khỏi sân; không dịch chuyển capsule đang enabled.
    public void TeleportTo(Vector3 worldPosition, Quaternion worldRotation)
    {
        _controller.enabled = false;
        transform.SetPositionAndRotation(worldPosition, worldRotation);
        _verticalSpeed = 0f;
        _grounded = false;
        _controller.enabled = true;
        _animator.SetFloat(SpeedId, 0f);
        _animator.SetFloat(VerticalSpeedId, 0f);
        _animator.SetBool(GroundedId, false);
    }
}
```

### 6.1. Đọc code theo trách nhiệm

1. **Input**: `Move` là Vector2, `Jump` dùng `WasPressedThisFrame()` để một lần nhấn chỉ khởi động một cú nhảy; `Sprint` dùng `IsPressed()` khi giữ nút.
2. **Movement**: hướng camera chiếu lên XZ, tốc độ nhân `Time.deltaTime`; chỉ một `CharacterController.Move` mỗi frame.
3. **Collision/Gravity**: tự tích phân vận tốc dọc, đọc `CollisionFlags.Below/Above` sau Move. Đụng trần thì dừng vận tốc đi lên.
4. **Animator**: `Speed` được chuẩn hóa về 0–1; `Grounded` và `VerticalSpeed` phản ánh tình huống thực tế, không chỉ Input Jump.
5. **Teleport**: tạm disable controller để chuyển root ra spawn mà không khiến capsule tự giải quyết overlap sai; đặt lại vận tốc để tránh rơi ngay sau respawn.
6. **Không điều khiển root motion**: Player root chỉ đi theo C#; chuyển động chân/tay của clip là **hình ảnh**, không phải nguồn dịch chuyển gameplay.

**Điều kiện của ví dụ:** `_runSpeed ≥ _walkSpeed` (mặc định 6≥3). Nếu chỉnh Inspector làm `walkSpeed > runSpeed`, BlendTree Speed có thể không khớp ý nghĩa; thêm validation hoặc khóa dải giá trị trong dự án thực. Với nhảy trên mép vực, mẫu không có **coyote time** hay **jump buffering** — đây là cải tiến gameplay sau khi nền tảng hoạt động.

**Không trộn physics controllers:** nếu chuyển sang Rigidbody động, phải viết lại logic dựa trên `Rigidbody` trong `FixedUpdate` và không tiếp tục dùng `CharacterController.Move` như chủ sở hữu vị trí thứ hai. Bài chọn CharacterController để prototype third-person gọn và dễ kiểm.

## 7. Code 2 — Camera orbit, follow và tránh vật cản

Tạo `Assets/Scripts/OrbitFollowCamera3D.cs`, gắn vào **Main Camera** độc lập với Player prefab. Kéo Player root vào `Target` và Input Action `Look`; trong `Occlusion Mask` chọn **Environment/Ground/Wall**, bỏ layer Player/Triggers để SphereCast không va vào chính nhân vật hoặc beacon.

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(Camera))]
public sealed class OrbitFollowCamera3D : MonoBehaviour
{
    [SerializeField] private Transform _target;
    [SerializeField] private InputActionReference _look;

    [Header("Camera orbit")]
    [SerializeField, Min(0.5f)] private float _distance = 4.5f;
    [SerializeField, Min(0.1f)] private float _focusHeight = 1.5f;
    [SerializeField] private float _pitch = 15f;
    [SerializeField] private float _minPitch = -30f;
    [SerializeField] private float _maxPitch = 65f;
    [SerializeField, Min(0.01f)] private float _mouseDegreesPerPixel = 0.15f;
    [SerializeField, Min(1f)] private float _stickDegreesPerSecond = 140f;
    [SerializeField, Min(0f)] private float _followSmoothTime = 0.04f;

    [Header("Collision")]
    [SerializeField] private LayerMask _occlusionMask;
    [SerializeField, Min(0.01f)] private float _sphereRadius = 0.2f;
    [SerializeField, Min(0f)] private float _wallPadding = 0.1f;

    private float _yaw;
    private Vector3 _followVelocity;
    private bool _lookEnabled = true;

    private void Awake()
    {
        if (_target == null || _look == null)
        {
            Debug.LogError("[Camera] Thiếu Target hoặc Look Action.", this);
            enabled = false;
            return;
        }

        _yaw = _target.eulerAngles.y;
        _pitch = Mathf.Clamp(_pitch, _minPitch, _maxPitch);
        SnapToTarget();
    }

    private void OnEnable()
    {
        if (_look != null && _look.action != null)
            _look.action.Enable();
        SetLookEnabled(true);
    }

    private void OnDisable()
    {
        if (_look != null && _look.action != null)
            _look.action.Disable();
        SetLookEnabled(false);
    }

    private void LateUpdate()
    {
        if (_target == null) return;

        if (_lookEnabled)
        {
            Vector2 look = _look.action.ReadValue<Vector2>();
            // Mouse delta đã là pixels/frame; stick là độ lệch mỗi frame.
            bool fromMouse =
                _look.action.activeControl != null &&
                _look.action.activeControl.device is Mouse;
            float factor = fromMouse
                ? _mouseDegreesPerPixel
                : _stickDegreesPerSecond * Time.unscaledDeltaTime;
            _yaw += look.x * factor;
            _pitch = Mathf.Clamp(
                _pitch - look.y * factor, _minPitch, _maxPitch);
        }

        PlaceCamera(snap: false);
    }

    public void SnapToTarget()
    {
        _followVelocity = Vector3.zero;
        if (_target != null) PlaceCamera(snap: true);
    }

    public void SetLookEnabled(bool value)
    {
        _lookEnabled = value;
        if (Mouse.current != null)
        {
            Cursor.lockState = value
                ? CursorLockMode.Locked : CursorLockMode.None;
            Cursor.visible = !value;
        }
    }

    private void PlaceCamera(bool snap)
    {
        Vector3 focus = _target.position +
                        Vector3.up * _focusHeight;
        Quaternion rotation = Quaternion.Euler(
            _pitch, _yaw, 0f);
        Vector3 backward = -(rotation * Vector3.forward);

        float actualDistance = _distance;
        bool blocked = Physics.SphereCast(
            focus, _sphereRadius, backward,
            out RaycastHit hit, _distance,
            _occlusionMask, QueryTriggerInteraction.Ignore);
        if (blocked)
        {
            actualDistance = Mathf.Max(
                0.2f, hit.distance - _wallPadding);
        }

        Vector3 desired = focus + backward * actualDistance;
        if (snap || blocked || _followSmoothTime <= 0f)
        {
            // Không mượt xuyên qua vách khi camera đang bị chặn.
            _followVelocity = Vector3.zero;
            transform.position = desired;
        }
        else
        {
            transform.position = Vector3.SmoothDamp(
                transform.position, desired, ref _followVelocity,
                _followSmoothTime);
        }

        transform.rotation = rotation;
    }
}
```

### 7.1. Vì sao camera làm việc trong `LateUpdate`?

Motor cập nhật vị trí Player trong `Update`, còn camera theo vị trí **sau khi motor chạy** trong `LateUpdate`, tránh lấy vị trí ở khung hình trước. Nếu nhân vật dùng Rigidbody/Interpolation, nên thống nhất cơ chế cập nhật/mức làm mượt để giảm jitter. Camera **không** nên tự thêm vận tốc ngang hoặc xoay root Player theo pitch — trách nhiệm của nó chỉ là góc nhìn.

**Phân tích vật cản:** `Physics.SphereCast` quét một thể tích từ focus về vị trí camera mong muốn. Nếu hit tường, script rút ngắn khoảng cách để không chui qua tường; với camera bị đè trong collider ngay từ đầu, SphereCast có thể không phát hiện overlap đúng như mong muốn. Trong sản phẩm thật, bổ sung `Physics.CheckSphere`/resolution khi focus nằm trong collider hoặc sử dụng hệ camera đã kiểm trên nhiều loại hình học. Đừng bật mọi layer trong mask khiến beacon/Player tự đẩy camera vào mặt nhân vật.

**Con trỏ và UI:** khi đang điều khiển, mouse cursor được khóa để quay camera; khi Win Panel hiện, `SetLookEnabled(false)` mở lại con trỏ cho nút Restart. Trên WebGL, pointer lock thường cần cử chỉ người dùng; nếu test browser, cần có nút “Click to focus” và xử lý ESC/unlock. Với người chơi gamepad, Canvas cần Navigation/EventSystem phù hợp, không chỉ click chuột.

### 7.2. Khi nào nên dùng Cinemachine?

Nếu prototype phát triển thành game nhiều góc máy, có trigger chuyển vùng camera, damping đặc thù, target group hoặc camera state transitions, cân nhắc **Cinemachine** package tương thích Unity 6 (giao diện/tên component có khác giữa Cinemachine 2 và 3). Nhưng hãy **chọn một hệ điều khiển**: khi Cinemachine đã lái Main Camera, tắt `OrbitFollowCamera3D`; không gắn cả hai để cùng ghi Transform mỗi frame.

## 8. Animation: model, Animator Controller và Blend Tree

### 8.1. Import nhân vật đúng loại rig

1. Import **FBX có xương/animation** (tự tạo hoặc có quyền sử dụng). Chọn FBX → **Rig**: `Humanoid` nếu avatar hình người và mapping hợp lệ; `Generic` nếu rig phi nhân hình, phải dùng clips/controller tương thích.
2. Xác nhận Avatar hợp lệ (nếu Humanoid), animation clips có vòng lặp cho Idle/Walk/Run, clip Jump và Fall không loop tùy thiết kế.
3. Đặt model là **child** của Player root; Animator trên model child, CharacterController và motor trên root. Scale model child sao cho chân trùng với đáy capsule.
4. Trên Animator component, **bỏ chọn Apply Root Motion**. Script điều khiển root motion qua CharacterController; nếu bật cả hai, model có thể trượt/đi lệch khỏi collider.
5. Gán `AC_Player.controller` vào Animator, kéo chính Animator component này vào field `_animator` của motor.

### 8.2. Thiết kế Animator Controller

Tạo đúng các parameters, **phân biệt chữ hoa/thường**:

| Parameter | Kiểu | Nguồn | Mục đích |
| --- | --- | --- | --- |
| `Speed` | **Float** 0..1 | Motor tính từ Move/Sprint | Chọn Idle/Walk/Run |
| `Grounded` | **Bool** | `CollisionFlags.Below` | Đi trên đất hay đang bay |
| `VerticalSpeed` | **Float** units/s | Motor sau gravity/collision | Phân Jump đi lên với Fall |

Tạo state `Locomotion` là **1D Blend Tree** sử dụng `Speed`:

| Threshold | Motion | Gợi ý |
| ---: | --- | --- |
| `0.0` | Idle | Đứng |
| `0.5` | Walk | Chạy chậm, với walk/run = 3/6 |
| `1.0` | Run | Chạy nhanh |

Đặt `Locomotion` làm **Default State**. Các state khác là `Jump` và `Fall`:

```text
                ┌───────────────────────────┐
                │ Locomotion (Blend Tree)   │
                │ Speed 0→0.5→1             │
                └──────────┬────────────────┘
                           │ Grounded=false,
                      ┌────┴─────────┐
                      │              │
             VerticalSpeed>0.1    VerticalSpeed<-0.1
                      ▼              ▼
                    Jump ────────► Fall
                      │   VerticalSpeed<0
                      └──────────┐   │
                                 ▼   ▼
                           Locomotion
                           Grounded=true
```

**Cấu hình transitions**: bỏ `Has Exit Time` ở các transition phụ thuộc physics; thêm thời gian blend ngắn (ví dụ **0,05–0,12 s**, tùy clip) và kiểm chuyển trạng thái khi nhảy thấp/chạm trần. Có thể tạo transition `Jump→Locomotion` và `Fall→Locomotion` với `Grounded=true` để tránh kẹt ở Jump khi chạm bệ ngay.

Nếu bạn chỉ có một clip Airborne, dùng một state `InAir` với condition `Grounded=false`; đó là một MVP hợp lệ hơn là ép dùng hai clip không tương thích. **Không dùng Animation Event làm nơi quyết định va chạm/đếm chiến thắng**: animation trình bày kết quả của movement/gameplay, không phải nguồn sự thật cho physics.

### 8.3. Làm sao kiểm animation khớp tốc độ?

Giả sử Walk clip có tốc độ biểu kiến 2,5 units/s nhưng controller đi 3; sẽ có **foot sliding**. Prototype cho phép sai số nhỏ để học, nhưng phải quan sát clip ở camera gần và hiệu chỉnh:

- Tốc độ clip/`Animator.speed` hoặc thresholds sao cho bước chân hợp vận tốc gameplay.
- `Animator.SetFloat(..., dampTime, deltaTime)` để tránh clip đổi đột ngột; đây **không phải** cách sửa vận tốc physics.
- Điều kiện transition không có hai nhánh đối nghịch trong cùng frame.
- Khi nhân vật dừng sát mép vực, grounded false và vertical speed âm thì phải vào Fall thay vì giữ Idle.
- Trên mobile nếu animation bị giật, phân biệt **frame time** với interpolation/Animator update và camera follow; không vội sửa keyframe khi nguyên nhân là CPU spike.

**Cấu hình avatar:** nếu model có hướng nhìn không trùng +Z của root, xoay **model child** cho đúng; không sửa motor để đi ngược camera chỉ nhằm bù asset. Tương tự, nếu import clip có transform offsets, xử lý avatar/clip settings thay vì thêm “dịch +0.5” ở mỗi frame.

## 9. Code 3 — Beacon, Portal và GameFlow hoàn thiện vòng chơi

Ta dùng một sự kiện va chạm đơn giản: khi CharacterController đi vào collider có `Is Trigger`, prefab gọi GameFlow. **GameFlow là nơi duy nhất** giữ `HashSet` các beacon đã lấy, trạng thái win và quy tắc quay về spawn. Vì thế một trigger phát hai lần không cộng đôi, và portal chưa đủ beacon sẽ không mở.

### 9.1. Prefab `PFB_Beacon`

Tạo Mesh 3D dễ thấy, thêm `SphereCollider` với **Is Trigger = true**, có thể gắn `Rigidbody` chọn **Is Kinematic = true**, **Use Gravity = false** để việc nhận trigger trong lab ổn định. Không thêm Rigidbody động để beacon rơi khỏi vị trí. Tạo script `Assets/Scripts/BeaconPickup3D.cs`:

```csharp
using UnityEngine;

[RequireComponent(typeof(Collider))]
public sealed class BeaconPickup3D : MonoBehaviour
{
    [SerializeField] private PrototypeGameFlow _gameFlow;
    private bool _taken;

    private void OnTriggerEnter(Collider other)
    {
        if (_taken || _gameFlow == null) return;

        ThirdPersonMotor3D player =
            other.GetComponentInParent<ThirdPersonMotor3D>();
        if (player == null) return;

        if (_gameFlow.TryCollect(this))
        {
            _taken = true;
            gameObject.SetActive(false);
        }
    }
}
```

**Vì sao `SetActive(false)`?** Khi nhặt thành công, prefab ẩn và collider ngừng phát trigger. Trạng thái `_taken` giúp bảo vệ nếu event trùng được gửi trước khi disable. `HashSet` của GameFlow là lớp bảo vệ thứ hai chống tính đôi. Với game lớn, pooling và audio/VFX thường cần một owner hiệu ứng riêng; không Instantiate/Destroy liên tục hàng nghìn vật phẩm chỉ vì demo dùng cách ẩn.

### 9.2. Prefab `PFB_GoalPortal`

Tạo hình khung cổng, thêm một **BoxCollider Is Trigger=true** bao vùng Player đi vào. Tạo `Assets/Scripts/GoalPortal3D.cs`:

```csharp
using UnityEngine;

[RequireComponent(typeof(Collider))]
public sealed class GoalPortal3D : MonoBehaviour
{
    [SerializeField] private PrototypeGameFlow _gameFlow;

    private void OnTriggerEnter(Collider other)
    {
        if (_gameFlow == null) return;
        if (other.GetComponentInParent<ThirdPersonMotor3D>() == null)
            return;

        _gameFlow.TryComplete();
    }
}
```

Khi Player vào portal quá sớm, GameFlow chỉ hiển thị thông báo “Chưa đủ beacon”, không khóa điều khiển. Người chơi rời vùng trigger, thu thập đủ rồi **quay lại portal**. Nếu muốn chiến thắng ngay khi nhặt beacon cuối trong vùng portal, thiết kế thêm logic xét `OnTriggerStay` hoặc trạng thái `playerInsidePortal`; mẫu hiện tại **chủ ý yêu cầu vào lại**.

### 9.3. `PrototypeGameFlow` quản lý HUD, thắng, respawn và restart

Tạo `Assets/Scripts/PrototypeGameFlow.cs`. Kéo các reference vào GameFlow instance của scene:

```csharp
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class PrototypeGameFlow : MonoBehaviour
{
    [Header("Scene references")]
    [SerializeField] private ThirdPersonMotor3D _player;
    [SerializeField] private OrbitFollowCamera3D _cameraRig;
    [SerializeField] private Transform _spawnPoint;
    [SerializeField] private TextMeshProUGUI _counterText;
    [SerializeField] private TextMeshProUGUI _messageText;
    [SerializeField] private GameObject _winPanel;

    [Header("Gameplay rules")]
    [SerializeField, Min(1)] private int _requiredBeacons = 3;
    [SerializeField] private float _fallY = -5f;

    private readonly HashSet<BeaconPickup3D> _collected =
        new HashSet<BeaconPickup3D>();
    private bool _completed;

    public int CollectedCount => _collected.Count;
    public bool Completed => _completed;

    private void Awake()
    {
        if (_winPanel != null) _winPanel.SetActive(false);
        RefreshHUD();
        ShowMessage("Thu thập đủ beacon rồi vào cổng.");
    }

    private void Update()
    {
        if (_completed || _player == null || _spawnPoint == null)
            return;

        if (_player.transform.position.y < _fallY)
        {
            _player.TeleportTo(
                _spawnPoint.position, _spawnPoint.rotation);
            if (_cameraRig != null)
                _cameraRig.SnapToTarget();
            ShowMessage("Bạn đã rơi khỏi sân. Đã quay về điểm đầu.");
        }
    }

    public bool TryCollect(BeaconPickup3D beacon)
    {
        if (_completed || beacon == null ||
            !_collected.Add(beacon))
            return false;

        RefreshHUD();
        if (_collected.Count >= _requiredBeacons)
            ShowMessage("Đã đủ beacon! Hãy tới cổng thoát.");
        else
            ShowMessage("Đã nhận beacon. Tiếp tục khám phá.");
        return true;
    }

    public bool TryComplete()
    {
        if (_completed) return false;

        int remaining = Mathf.Max(
            0, _requiredBeacons - _collected.Count);
        if (remaining > 0)
        {
            ShowMessage("Cần thêm " + remaining +
                        " beacon để mở cổng.");
            return false;
        }

        _completed = true;
        if (_player != null)
            _player.SetControlEnabled(false);
        if (_cameraRig != null)
            _cameraRig.SetLookEnabled(false);
        if (_winPanel != null)
            _winPanel.SetActive(true);
        ShowMessage("Hoàn thành! Bạn có thể chơi lại.");
        return true;
    }

    public void Restart()
    {
        Scene scene = SceneManager.GetActiveScene();
        if (scene.buildIndex < 0)
        {
            Debug.LogError(
                "[GameFlow] Scene không nằm trong Player build list.");
            return;
        }
        SceneManager.LoadScene(scene.buildIndex, LoadSceneMode.Single);
    }

    private void RefreshHUD()
    {
        if (_counterText != null)
        {
            _counterText.text = "Beacon: " +
                Mathf.Min(_collected.Count, _requiredBeacons) +
                "/" + _requiredBeacons;
        }
    }

    private void ShowMessage(string message)
    {
        if (_messageText != null)
            _messageText.text = message;
    }
}
```

**Luồng hoạt động:**

1. Game bắt đầu, `_collected.Count=0`, Win Panel hidden, HUD `0/3`.
2. Khi Player đi qua beacon, `TryCollect` thêm **instance** vào `HashSet`, cập nhật HUD và ẩn beacon.
3. Vào portal trước thời điểm đủ 3, `TryComplete` trả false và hiển thị số beacon còn thiếu.
4. Khi đủ 3, vào portal → `_completed=true`, motor không nhận Move/Jump, camera ngừng đọc Look và mở khóa con trỏ để click **Restart**.
5. Khi rơi ngoài sân (`worldY < -5`), GameFlow gọi `TeleportTo` và `SnapToTarget`; số beacon **đã nhặt vẫn được giữ**, vì respawn không phải Restart.
6. Nút Restart reload lại scene có trong Build Profiles, toàn bộ prefab/beacon trở về trạng thái trước khi chơi.

**Giới hạn cần hiểu:** đây là lưu tiến độ **trong một lượt chơi**, không có save disk. `HashSet<BeaconPickup3D>` dùng tham chiếu tới instance trong scene; khi reload scene, tất cả bị tạo lại. Với nhiều scene/Addressables, phải chuyển sang **stable IDs** và một GameState có vòng đời rõ ràng, không lưu object references để làm save schema.

### 9.4. Optional: âm thanh/SFX và feedback

Để có cảm giác gameplay, thêm AudioSource vào GameFlow hoặc một AudioManager local; khi nhặt beacon, gọi `PlayOneShot(pickupClip)` trước khi ẩn prefab. **Không** phát âm thanh từ AudioSource trên beacon rồi `SetActive(false)` ngay: audio có thể bị dừng cùng GameObject. Thêm ParticleSystem nhỏ tại vị trí beacon nhưng kiểm pooling/lifecycle. Các hiệu ứng chỉ phản hồi kết quả do GameFlow đã xác nhận; không để ParticleSystem event tự tăng đếm beacon.

## 10. Kết nối Inspector từ prefab tới scene: bước thường bị bỏ sót

### 10.1. Tạo prefab và gán reference

| Vật thể | Field | Kéo vào Inspector |
| --- | --- | --- |
| **Player prefab instance** | `_cameraTransform` | **Main Camera trong scene** |
| **Player prefab** | `_animator` | Animator của model child trong cùng prefab |
| **Player prefab** | `_move/_jump/_sprint` | References từ `PrototypeControls.inputactions` |
| **Main Camera** | `_target` | Transform của Player **instance** |
| **Main Camera** | `_look` | Look ActionReference |
| **Main Camera** | `_occlusionMask` | Environment/Ground/Wall; loại Player và triggers |
| **Beacon instances** | `_gameFlow` | `PrototypeGameFlow` component trong scene |
| **Portal instance** | `_gameFlow` | `PrototypeGameFlow` component trong scene |
| **GameFlow** | `_player`, `_cameraRig`, `_spawnPoint` | Player, Camera và SpawnPoint **instances** |
| **GameFlow** | `_counterText/_messageText/_winPanel` | TMP texts và Win Panel trong Canvas |
| **Restart Button** | OnClick | `GameFlow.Restart()` |

**Prefab asset không thể lưu reference trực tiếp tới đối tượng Scene không thuộc prefab đó.** Khi kéo Main Camera vào field `_cameraTransform` trên **Player instance**, Unity lưu thành **scene instance override**; không thể giả định Player prefab asset sẽ mang reference tới Camera của mọi scene. Nếu spawn Player runtime từ prefab, cần một **scene bootstrapper** cấp camera/flow references khi instantiate. Bài này dùng một Player instance đặt sẵn để tập trung vào tích hợp nhân vật–camera–animation.

### 10.2. Kiểm từng phần trước khi chạy toàn scene

1. **Tắt Renderer của model**, dùng capsule để kiểm Movement/Jump/CharacterController. Không gắn Animator Controller trước khi motor ổn.
2. Bật camera theo sau, thử W khi camera yaw 0/90/180 và di chuyển quanh cột: nếu Player “bay”, kiểm loại Y khỏi camera.forward.
3. Bật model/Animator, kiểm Avatar/clip và **Apply Root Motion=false**; quan sát Animator Parameters trong Play Mode.
4. Đặt một beacon trước mặt, đi qua và kiểm HUD tăng **chính xác 1**.
5. Đặt portal ngay cạnh spawn, đi vào khi chưa đủ và kiểm không thắng. Di chuyển ra ngoài vùng trigger.
6. Thu thập đủ 3, trở về portal, Win Panel phải hiện và có thể click Restart.
7. Chạy ra khỏi Ground, bị rơi dưới `_fallY` và respawn; kiểm beacon count không giảm và camera theo sát.
8. Chạy **Windows Player build**: mọi action, model clip, UI font/TMP, scene build list phải hoạt động ngoài Editor.

### 10.3. Collision matrix và trigger

Nếu trigger không chạy, kiểm:

- SphereCollider/BoxCollider có `Is Trigger` và **đủ lớn** để capsule Player giao vùng.
- Player root có **CharacterController được bật** và đang di chuyển bằng `Move`; nếu dựa vào trigger vật lý trên cấu hình khác, thêm Rigidbody **kinematic** cho object trigger như phần 9.
- **Project Settings → Physics → Layer Collision Matrix** cho phép layer Player giao với layer Pickup/Portal. `Physics.IgnoreLayerCollision` hoặc layer riêng có thể chặn sự kiện.
- Callback `OnTriggerEnter(Collider other)` ở GameObject có collider/trigger đúng, script active; không đặt nhầm trong child chỉ có renderer mà không collider.
- `GetComponentInParent<ThirdPersonMotor3D>()` tìm đúng motor trên Player root. Nếu nhân vật có nhiều colliders phụ (ragdoll) và không muốn tính nhiều lần, `_taken + HashSet` đã ngăn đếm đôi.

**Đừng cho pickup có collider thường chặn nhân vật**: trigger không phải vật cản vật lý, còn platform/wall phải là collider **không trigger** để CharacterController và camera collision có tác dụng.

## 11. Kiểm thử tích hợp: từ một method đúng đến cả scene đúng

### 11.1. Vì sao cần cả EditMode, PlayMode và Player?

| Lớp test | Kiểm được | Chưa kiểm được |
| --- | --- | --- |
| **EditMode/unit** | Công thức nhảy, tính hướng XZ, guard đếm beacon nếu tách logic thuần | Collider/CharacterController, input thật, animation runtime |
| **PlayMode/integration** | Load scene, UI, motor, Animator, trigger, restart | Khác biệt GPU/driver/input OS của Player |
| **Player trên target** | Cursor lock, camera, shader, collider, UI font và frame time của build | Mọi thiết bị khác chưa thử |

Đừng kết luận “mọi thứ ổn” vì Console trong Editor không có lỗi đỏ. Một prefab có missing material hoặc scene chưa được bật trong Build Profiles có thể chạy được ở Editor nhưng thất bại trong Player. Ngược lại, một PlayMode test gọi thẳng `TryComplete` có thể PASS dù **OnTriggerEnter của portal không chạy**; vẫn cần test end-to-end bằng cách điều khiển nhân vật đi qua collider thật.

### 11.2. Test PlayMode cho quy tắc đếm, không cần mô phỏng phím

Ví dụ test tự động sau chỉ kiểm **quy tắc GameFlow**, không thay test collider. Tạo `Assets/Tests/PlayMode/PrototypeFlowTests.cs` trong PlayMode test assembly đã thiết lập Unity Test Framework/NUnit.

```csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

public sealed class PrototypeFlowTests
{
    [UnityTest]
    public IEnumerator ThreeDistinctBeaconsAreRequiredToWin()
    {
        AsyncOperation load = SceneManager.LoadSceneAsync(
            "PrototypeArena3D", LoadSceneMode.Single);
        Assert.IsNotNull(load);
        yield return load;

        var flow = Object.FindFirstObjectByType<PrototypeGameFlow>();
        var beacons = Object.FindObjectsByType<BeaconPickup3D>(
            FindObjectsSortMode.None);

        Assert.IsNotNull(flow);
        Assert.AreEqual(3, beacons.Length,
            "Scene workshop phải có đúng 3 beacon đang active.");
        Assert.AreEqual(0, flow.CollectedCount);
        Assert.IsFalse(flow.TryComplete(),
            "Vào portal khi chưa đủ beacon không được thắng.");

        Assert.IsTrue(flow.TryCollect(beacons[0]));
        Assert.IsFalse(flow.TryCollect(beacons[0]),
            "Cùng một instance không được đếm hai lần.");
        Assert.AreEqual(1, flow.CollectedCount);

        Assert.IsTrue(flow.TryCollect(beacons[1]));
        Assert.IsFalse(flow.TryComplete());

        Assert.IsTrue(flow.TryCollect(beacons[2]));
        Assert.AreEqual(3, flow.CollectedCount);
        Assert.IsTrue(flow.TryComplete());
        Assert.IsTrue(flow.Completed);
        Assert.IsFalse(flow.TryComplete(),
            "Không được báo thắng hai lần.");
    }
}
```

**Điều kiện test:** trong scene chỉ có ba `BeaconPickup3D` active và `GameFlow` không bị script khác thay đổi trạng thái. Test gọi `TryCollect` trực tiếp, nên không tự gọi `SetActive(false)` như callback ở `BeaconPickup3D`; điều đó chấp nhận được vì đang kiểm **logic đếm một lần**. Việc trigger thật có xảy ra khi capsule vào SphereCollider phải được xác minh ở T10–T12 trong ma trận bên dưới.

Với bài kiểm camera/movement, muốn test tự động có thể tạo **InputTestFixture** (package Input System testing) và gửi input giả, hoặc tách phép toán hướng camera thành hàm thuần. Đừng vừa gọi các API đọc phím thật vừa test headless mà không giả lập Input System có kiểm soát.

### 11.3. Test riêng animation bằng cửa sổ Animator

Trong Play Mode mở **Window → Animation → Animator** và chọn Model:

1. Đứng yên → `Speed≈0`, `Grounded=true`, Locomotion hiển thị Idle.
2. Giữ W → `Speed≈0,5`, Walk; giữ Sprint → `Speed≈1`, Run.
3. Nhấn Jump → `Grounded=false`, `VerticalSpeed>0`, chuyển Jump; khi lên đỉnh `VerticalSpeed≈0`.
4. Khi rơi `VerticalSpeed<0` chuyển Fall; khi chạm đất `Grounded=true` trở lại BlendTree.
5. Nhấn Jump trên không → không bật một cú nhảy thứ hai.
6. Respawn bằng cách rơi khỏi sân → Animator không kẹt Fall vô thời hạn sau khi Player đặt lại tại SpawnPoint.

Các clip có thời gian blending/exit khác nhau có thể làm trạng thái hiển thị trễ vài frame, nhưng **state logic** vẫn phải đúng. Nếu Player di chuyển nhanh mà mesh chạy tại chỗ, kiểm Root Motion/motor reference/clip trước khi thay toàn bộ code.

## 12. Kiểm hiệu năng và chất lượng prototype trên thiết bị đích

### 12.1. Đặt budget để biết “đạt” nghĩa là gì

Trong workshop, giả định nhóm muốn bản Windows đạt **60 FPS** ở cảnh blockout và bản Android tầm trung (khi đã thêm touch controls) đạt **30 FPS**:

\[
\mathrm{Budget}_{60}=\frac{1000}{60}\approx16,67\ \text{ms/frame};
\qquad
\mathrm{Budget}_{30}=\frac{1000}{30}\approx33,33\ \text{ms/frame}.
\]

Đây là **ngưỡng của bài mô phỏng**, không phải tiêu chuẩn Unity bắt buộc. Nếu game là VR/XR hoặc nhắm thiết bị 120 Hz, yêu cầu độ trễ và frame budget khác.

| Mục | Đo/thử thế nào | Điều cần chú ý |
| --- | --- | --- |
| CharacterController + script | Unity Profiler CPU Timeline trên Development Player | Một lần Move/frame, không `GetComponent` trong vòng nóng |
| Camera SphereCast | Profiler markers nếu cần; thử hành lang/cột | Một query có thể đủ MVP; tăng nhiều camera sẽ tăng chi phí |
| Animator/SkinnedMesh | Animator/Rendering/CPU/GPU Profiler | Clip import, skinning, mesh complexity, root motion settings |
| UI/beacon trigger | GC Alloc và frame time lúc nhặt | Không instantiate/destroy/VFX lớn mỗi lần |
| Material/shader/lighting | Frame Debugger + GPU profiler theo target | URP variants, bóng đổ, overdraw, texture memory |
| Scene restart | Thử nhiều lần, quan sát memory và missing refs | UI/EventSystem/cursor/input reset đúng |

**Tránh kết luận chỉ từ Editor:** bật gizmos, Inspector/Scene view và Profiler trong Editor có overhead. Đo **Development Player** để chẩn đoán; xác minh lại hành vi và frame pacing trên **Release Player** không có deep instrumentation. Khi phân tích bottleneck, phân biệt CPU, GPU, animation và physics; không đổ lỗi camera chỉ vì FPS thấp sau khi vừa thêm hiệu ứng ánh sáng.

### 12.2. Mẫu protocol benchmark

1. Dùng cùng build ID, quality profile, độ phân giải, frame cap, trình điều khiển và scene.
2. Chạy warm-up ổn định, ví dụ 10 giây không tương tác, để shader/import/runtime sẵn sàng.
3. Thu tối thiểu **1.200 frames** cho kịch bản đi quanh sân, quay camera qua cột, nhảy và nhặt beacon; ghi **median/P95/P99 frame time**.
4. Lặp **3 lượt** trên cùng thiết bị, quan sát nhiệt và các tác vụ nền.
5. Ghi phân bố theo thao tác: Idle, Move/Jump, Camera occlusion, Beacon pickup, Win/Restart. Một spike ở Restart cần được mô tả khác với spike mỗi frame combat.
6. Nếu hệ bị nghẽn ở GC/VFX, thử cấu hình tối giản trước khi sửa motor; nếu nghẽn CPU CharacterController, kiểm collision geometry/move frequency.

**Không bịa số liệu:** nếu chưa có bản Player thì điền `NOT MEASURED`, không lấy một FPS giả định làm kết quả test. Với mobile, camera input cần được thiết kế on-screen trước rồi mới công bố A01–A05 đạt trên Android.

### 12.3. Giải quyết mức ưu tiên khi tối ưu

| Quan sát | Hướng điều tra trước | Không nên làm |
| --- | --- | --- |
| Mỗi lần quay camera có hitch | SphereCast mask, occluder count, GC, Player GPU | Tắt hết collision camera và chấp nhận xuyên tường |
| Nhân vật giật khi đáp | Move/gravity/grounded, clipping, Animator transitions | Thêm `Lerp` tùy tiện vào mọi Transform |
| Foot sliding | Clip speed/BlendTree/root motion | Tăng speed gameplay để khớp một clip mà phá level design |
| Win Panel hiện chậm | Canvas rebuild, VFX/SFX instantiation, font | Bỏ điều kiện thắng/chuyển scene |
| Rơi khỏi sân rồi giật camera | Teleport và camera SnapToTarget, collision mask | Bật Rigidbody động thứ hai |
| UI không click được sau Win | Cursor lock, EventSystem, Raycast Target/canvas order | Tắt camera nhưng quên mở khóa cursor |

## 13. Ma trận 24 ca kiểm thử chấp nhận

| ID | Trường hợp | Kết quả mong đợi |
| --- | --- | --- |
| **T01** | Không gán `Move` action | Console báo lỗi cấu hình, không tự tạo input giả |
| **T02** | Nhấn W khi camera yaw=0° | Di chuyển theo hướng forward XZ của camera |
| **T03** | Xoay camera yaw=90° rồi nhấn W | Di chuyển tương ứng với yaw, không bị khóa world +Z |
| **T04** | Nhấn W+D | Vector bị clamp ≤1, không chạy nhanh √2 lần |
| **T05** | Giữ Sprint | Tốc độ lớn hơn Walk, `Speed≈1` |
| **T06** | Nhấn Jump trên mặt đất | Nhảy một lần, quỹ đạo hợp lý |
| **T07** | Nhấn Jump khi đang bay | Không nhảy thêm; không thể air jump vô hạn |
| **T08** | Đụng trần khi nhảy | Vận tốc đi lên bị reset, không xuyên trần |
| **T09** | Rơi và đáp | Grounded trở true, Animator về Locomotion |
| **T10** | Trigger beacon lần đầu | HUD tăng 0/3→1/3, beacon ẩn |
| **T11** | Cùng beacon nhận trigger lặp | Không đếm hai lần |
| **T12** | Hai beacon khác nhau | HUD đúng 2/3, không dùng reference trùng |
| **T13** | Vào cổng khi count=0/1/2 | Không thắng, có thông báo số còn thiếu |
| **T14** | Thu đủ 3 rồi quay lại cổng | Thắng, Win Panel hiện, Input Player dừng |
| **T15** | Vào cổng thêm lần nữa sau thắng | Không phát sinh trạng thái thắng trùng |
| **T16** | Nhấn Restart bằng chuột | Cursor mở trên Win; reload scene về 0/3 |
| **T17** | Rơi dưới `_fallY` | Teleport, camera snap, không mất số beacon |
| **T18** | Xoay camera sát tường/cột | Không xuyên vật cản quan trọng |
| **T19** | Di chuyển chuột và gamepad cùng cường độ quy ước | Sensitivity được tune riêng, không bị nhân dt hai lần |
| **T20** | Gamepad điều khiển Player và UI | Move/Look/Jump/Restart hoạt động với navigation |
| **T21** | Thay đổi camera pitch đến giới hạn | Pitch clamp, không đảo ngược camera bất ngờ |
| **T22** | Model có Root Motion đang bật | Test cấu hình FAIL, tắt để motor sở hữu vị trí |
| **T23** | Scene build list thiếu `PrototypeArena3D` | Test build gate FAIL, không coi Editor PASS là đủ |
| **T24** | Windows Player ở FPS thấp và cao | Chuyển động theo thời gian, animation và UI vẫn nhất quán |

### 13.1. Ca âm tính quan trọng

**N1 — Camera tự chui vào Player:** tạm bật layer Player trong `OcclusionMask`. Quan sát SphereCast chạm capsule và đưa camera quá sát. Sửa bằng mask bỏ Player/Triggers, **không** xóa collider Player.

**N2 — Animation kéo capsule:** bật Apply Root Motion trên Animator và chạy. Nếu mesh lệch khỏi root/collider, khôi phục Root Motion Off và xác minh child transform/clip import; không bù ngẫu nhiên bằng code dịch ngược.

**N3 — Portal thắng khi nhặt trùng:** thử kích hoạt lại cùng beacon object; HashSet phải chỉ tính một instance. Nếu có một beacon trùng prefab **nhưng khác scene instance**, đó là **hai** vật phẩm khác nhau và được tính riêng theo thiết kế.

**N4 — Restart không phản hồi trên Player:** kiểm `EventSystem`, `InputSystemUIInputModule`, Win Panel Raycast Targets, Cursor.lockState, OnClick wiring và scene build index. Tránh “sửa” bằng cách gọi `SceneManager.LoadScene` mỗi frame.

### 13.2. Điều kiện hoàn thành prototype

- **Không có compiler errors**, scene chạy ở PlayMode và Player.
- Có **đủ cả ba hệ**: Player điều khiển được, Camera không rơi khỏi target, Animator phản ánh vận động.
- Game loop 0/3 → 3/3 → portal → Win → Restart hoàn chỉnh và xác minh qua trigger thật.
- Mỗi prefab/scene instance có reference đúng, không null, không missing script/material.
- Không báo hỗ trợ platform/Input mode nếu chưa có UI bindings và test thực.
- Có ghi nhận giới hạn còn lại (coyote time, save, camera overlap, mobile controls) thay vì coi prototype là sản phẩm release-ready.

## 14. Bài tập tự kiểm tra và phép tính

### Đề bài

1. Nhân vật dùng `walkSpeed=3 units/s`. Trong một frame `Δt=1/60 s` và giữ hướng ngang đơn vị, độ dời dự kiến là bao nhiêu?
2. Nếu nhấn W và D cùng giá trị 1 nhưng **không clamp magnitude**, tốc độ ngang lớn hơn đi thẳng bao nhiêu lần?
3. Với `gravity=-24 units/s²` và `jumpHeight=1,4 units`, tính `v_y0` và thời gian lên đỉnh theo mô hình liên tục.
4. `CharacterController.Move` nhận argument `direction*6` mà **không nhân `deltaTime`** trong `Update`. Nếu frame rate tăng từ 30 lên 120, tốc độ sai thay đổi thế nào?
5. Camera yaw đổi 90°, bạn vẫn dùng world `Vector3.forward` cho Input W. Người chơi quan sát lỗi gì? Nêu công thức đúng.
6. `Animator.Speed` dùng thresholds 0, 0,5, 1. Với Walk=3 và Run=6, khi giữ W bình thường script nên gửi khoảng bao nhiêu? Khi Sprint?
7. Người chơi nhặt beacon 1 và nó phát `OnTriggerEnter` hai lần trước khi bị ẩn. GameFlow cần dùng cấu trúc và điều kiện nào để HUD không lên 2/3?
8. Khi portal yêu cầu 3 beacon nhưng người chơi mới có 2, `TryComplete` trả giá trị gì? HUD/message nên hiện gì?
9. Camera SphereCast chạm collider của chính Player, camera bị đẩy sát mặt. Không nên bỏ CharacterController; cấu hình gì cần sửa?
10. Từ độ phân giải frame budget 60 FPS và 30 FPS, tính số ms/frame. Nếu Android đo P95 = **38 ms** với ngưỡng giả định 33,33 ms, vượt bao nhiêu ms và bao nhiêu phần trăm?
11. Prototype chạy tốt trong Editor nhưng Player bấm Restart không có tác dụng; nêu ít nhất bốn vùng cần kiểm.
12. Rơi khỏi sân dẫn tới `TeleportTo` ở SpawnPoint nhưng còn `_verticalSpeed=-20`; vì sao đó là lỗi và code đã xử lý thế nào?

### Tự đối chiếu

- **1:** `3×(1/60)=0,05 unit/frame`, chưa tính collision.
- **2:** Vector (1,1) có độ dài `√2≈1,414`, nên nhanh hơn khoảng **41,4%** nếu không clamp.
- **3:** `v_y0=√(2×24×1,4)=√67,2≈8,20 units/s`; `t_up≈8,20/24≈0,342 s`. Cộng cả lên/xuống cùng độ cao ≈0,683 s.
- **4:** Nếu gửi `6 units mỗi frame`, tổng đi sai thành **180 units/s ở 30 FPS** và **720 units/s ở 120 FPS**, tăng **4 lần**; phải truyền `6*Time.deltaTime`.
- **5:** W vẫn đi world +Z dù camera đã quay, gây cảm giác điều khiển sai hướng. Dùng `ProjectOnPlane(camera.forward, up)` và camera.right trên XZ, nhân input và chuẩn hóa/clamp.
- **6:** Walk gửi `3/6=0,5`, Sprint gửi `1,0` khi input đầy đủ; các giá trị analog thấp hơn được nhân theo input magnitude.
- **7:** Có `bool _taken` ngay pickup và `HashSet<BeaconPickup3D>` ở GameFlow; chỉ khi `_collected.Add(instance)` trả true mới tăng đếm.
- **8:** `false`; không bật Win Panel, hiện “Cần thêm 1 beacon để mở cổng.” và cho Player tiếp tục di chuyển.
- **9:** Sửa **OcclusionMask** để loại Player và Trigger, chỉ raycast các lớp môi trường phù hợp; giữ CharacterController để gameplay collision.
- **10:** `1000/60≈16,67 ms` và `1000/30≈33,33 ms`. Vượt `38−33,33=4,67 ms`, tương đương `4,67/33,33×100≈14,01%`. Cần đo CPU/GPU trên device mới biết bottleneck.
- **11:** Kiểm EventSystem/InputSystemUIInputModule; Cursor lock/unlock; Button OnClick reference; Win Panel Canvas/RaycastTarget/sorting; Scene Build Profile enabled/buildIndex; Console/Player log.
- **12:** Nếu vẫn giữ vận tốc rơi cũ, frame kế tiếp dễ khiến Player rơi xuyên sàn/respawn lặp lại. `TeleportTo` tắt controller tạm, đặt position/rotation và **reset `_verticalSpeed=0`**, sau đó bật controller lại.

## 15. Troubleshooting — lỗi tích hợp thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| WASD không di chuyển | Action Map/Binding/Reference thiếu, active input handling sai | Kiểm Input Actions, Enable/Disable owner và Inspector |
| Gamepad chạy chéo nhanh | Chưa clamp input | `Vector2.ClampMagnitude(input,1)` và clamp hướng |
| W vừa đi vừa bay khi camera ngước | Dùng camera.forward có Y | ProjectOnPlane hướng camera về XZ |
| Bấm Jump nhưng không lên | Grounded false, gravity sai dấu, Jump binding thiếu | Kiểm `isGrounded` từ Move trước và jump formula |
| Giữ Jump thì nhân vật nhảy mãi | Dùng `IsPressed` thay `WasPressedThisFrame`, thiếu grounded gate | Chỉ nhảy một lần khi đã grounded |
| Nhân vật đứng trên dốc bị rung | Skin Width/Step Offset/Slope Limit hoặc displacement | Kiểm collider scale, MinMoveDistance, một Move/frame |
| Player xuyên vật cản | Collider là Trigger, layer matrix bỏ va chạm | Dùng collider không trigger cho tường/sàn |
| Camera nhìn xuyên tường | OcclusionMask thiếu layer môi trường | Bổ sung đúng mask, kiểm SphereCast |
| Camera bị đẩy sát đầu Player | Mask chứa layer Player hoặc SphereCast hit trigger | Bỏ Player/trigger khỏi mask |
| Camera giật khi respawn | Không gọi SnapToTarget hoặc camera follow ở Update | Snap sau teleport và follow trong LateUpdate |
| Mouse quay sai tốc độ khi FPS đổi | Nhân mouse delta với `Time.deltaTime` | Phân loại Mouse vs stick để scale đúng |
| Mouse không click Win Panel | Cursor vẫn Locked hoặc UI module thiếu | `SetLookEnabled(false)` + EventSystem |
| Animator luôn Idle | Thiếu Animator reference/parameters hoặc clip | Kiểm Animator và `Speed` ở Play Mode |
| Animator trượt chân | Clip speed không khớp motor, Root Motion bật | Tắt Root Motion, tune threshold/clip |
| Jump kẹt không về Locomotion | Transition thiếu Grounded=true, exit time sai | Kiểm transition conditions, tắt Has Exit Time phù hợp |
| Model đi xa khỏi capsule | Model child offset/root motion | Chỉnh prefab child local transform/clip import |
| Beacon không được nhặt | Trigger/layer/collider/rigidbody setup hoặc GameFlow reference rỗng | Kiểm scene prefab instance và OnTriggerEnter |
| Beacon đếm hai lần | Nhiều callbacks/instances, thiếu HashSet | `_taken + HashSet` theo instance |
| Portal cho thắng quá sớm | TryComplete không kiểm số lượng | GameFlow giữ required count, gate false khi chưa đủ |
| Portal không thắng dù đủ beacon | Chưa rời/đi vào lại trigger, GameFlow reference thiếu | Thử exit/re-enter, kiểm wiring |
| Restart không hoạt động trên Player | Scene buildIndex=-1 hoặc Button OnClick sai | Bật scene trong Build Profiles, kiểm Player log |
| Rơi mãi sau respawn | Vận tốc âm chưa reset, spawn nằm ngoài Ground | Reset vertical speed và kiểm spawn height |
| FPS thấp dù scene ít object | GPU shader/shadows, CPU Animator/Physics, VSync | Profile Player thực tế; không đoán |

## 16. Tổng kết và nguồn Unity chính thức

Một **prototype 3D có nhân vật, camera và animation** tốt phải có một vòng tương tác hoàn chỉnh, không chỉ từng script riêng lẻ:

1. **Dựng sân và CharacterController** trước, xác minh collider/scale/ground.
2. **Input System** cấp Move/Jump/Sprint cho Motor và Look cho Camera; action ownership rõ ràng.
3. **Motor** dịch chuyển theo hướng camera XZ, tự tích phân gravity và gọi `CharacterController.Move` một lần/frame.
4. **Camera** cập nhật trong `LateUpdate`, giới hạn pitch, dùng `SphereCast` với mask đúng để tránh vật cản.
5. **Animator** nhận `Speed/Grounded/VerticalSpeed`, BlendTree Idle/Walk/Run và Jump/Fall; **Root Motion tắt** khi script sở hữu di chuyển.
6. **Gameplay** được nối bằng prefab triggers, GameFlow đếm từng beacon một lần, portal kiểm điều kiện, Win UI và Restart.
7. **QA thực hành** kiểm input/animation, collider, camera, respawn, UI và scene build; **Profiler trên Player** mới trả lời câu hỏi hiệu năng.
8. **Khi mở rộng** hãy cân nhắc Cinemachine, Input System nhiều người chơi/on-screen touch, save game và scene lifecycle theo yêu cầu, không thêm vô điều kiện vào MVP.

### Tài liệu Unity chính thức

- [Unity 6 — CharacterController.Move API và quy tắc không tự áp gravity](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/CharacterController.Move.html)
- [Unity 6 — CharacterController.isGrounded (lần Move gần nhất)](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/CharacterController-isGrounded.html)
- [Unity 6 — CharacterController và các tham số capsule/step/slope](https://docs.unity3d.com/6000.0/Documentation/Manual/class-CharacterController.html)
- [Unity 6 — Animator.SetFloat với dampTime và deltaTime](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Animator.SetFloat.html)
- [Unity 6 — Physics.SphereCast cho camera occlusion](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Physics.SphereCast.html)
- [Unity Input System 1.14 — InputAction, ReadValue, WasPressedThisFrame](https://docs.unity.cn/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.InputAction.html)
- [Unity Input System — Actions và Enable/Disable](https://docs.unity.cn/Packages/com.unity.inputsystem@1.0/manual/Actions.html)
- [Unity 6 — Animator Controller và Blend Trees](https://docs.unity3d.com/6000.0/Documentation/Manual/class-BlendTree.html)
- [Unity 6 — SceneManager.LoadScene API](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/SceneManagement.SceneManager.LoadScene.html)
- [Unity 6 — Profiling applications and Player builds](https://docs.unity.cn/6000.0/Documentation/Manual/profiler-profiling-applications.html)
