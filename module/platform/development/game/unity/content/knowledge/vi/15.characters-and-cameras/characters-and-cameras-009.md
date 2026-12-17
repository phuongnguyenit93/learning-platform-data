# Phối hợp camera, animation và nhập liệu để đạt cảm giác điều khiển

> **Chương:** Nhân vật và camera  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi bằng C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một nhân vật có thể di chuyển đúng 5 m/s nhưng vẫn tạo cảm giác “nặng tay”: nhấn phím xong nhân vật quay chậm, chân chạy sai tốc độ, camera trễ quá lâu hoặc góc nhìn giật khi khung hình thay đổi. **Cảm giác điều khiển (game feel)** không chỉ là tốc độ di chuyển, mà là kết quả phối hợp giữa **ý định người chơi**, **chuyển động thực tế**, **animation** và **cách camera trình bày chuyển động đó**.

Bài này dựng một bộ điều khiển nhân vật góc nhìn thứ ba (third-person) trong Unity 3D. Người học dùng **Input System**, **CharacterController**, **Animator** và camera orbit/follow để hiểu đường truyền dữ liệu và cách chọn thời điểm cập nhật. Cuối bài có bảng thông số thử nghiệm, cách phân tích lỗi và hướng mở rộng bằng Cinemachine.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt đầu vào người chơi (`Move`, `Look`, `Jump`, `Sprint`) với chuyển động thực tế sau khi va chạm.
2. Chọn **một hệ thống sở hữu vị trí nhân vật**: `CharacterController`, `Rigidbody` hoặc root motion, thay vì để nhiều script cùng điều khiển.
3. Chuyển vector di chuyển từ không gian camera sang hướng trên mặt phẳng ngang; giữ tốc độ đi chéo nhất quán.
4. Dùng gia tốc, giảm tốc và tốc độ quay để điều chỉnh cảm giác phản hồi.
5. Cập nhật Animator bằng trạng thái chuyển động thực tế, thiết lập Blend Tree đi bộ/chạy và tránh xung đột root motion.
6. Điều khiển camera theo mục tiêu trong `LateUpdate`, tách **Look** chuột khỏi look gamepad về đơn vị và thời gian.
7. Nhận biết độ rung do thứ tự cập nhật, xoay nhân vật, pivot camera, va chạm và cài đặt Animation/Physics.
8. Tạo scene thử nghiệm hoàn chỉnh và điều chỉnh từng tham số dựa trên quan sát, không thay nhiều giá trị cùng lúc.

## 2. Mô hình phối hợp: ai đọc, ai quyết định, ai hiển thị?

Một pipeline dễ kiểm soát:

```mermaid
flowchart LR
    A["Thiết bị: bàn phím / gamepad / chuột"] --> B["Input Actions: Move, Look, Jump, Sprint"]
    B --> C["Character Motor: hướng, tốc độ, nhảy, va chạm"]
    C --> D["Trạng thái thực: velocity, grounded, heading"]
    D --> E["Animator: Idle / Walk / Run / Jump"]
    D --> F["Camera: follow pivot, xoay, độ trễ"]
    F --> G["Hình ảnh cuối cùng trên màn hình"]
    E --> G
```

Mỗi hệ thống có trách nhiệm riêng:

| Khối | Đọc | Ghi | Không nên làm |
| --- | --- | --- | --- |
| **Input** | Thiết bị qua Input Action | Ý định: vector di chuyển, nhảy, chạy nhanh, đổi góc nhìn | Tự sửa vị trí nhân vật ở nhiều callback khác nhau. |
| **Motor** | Input, camera forward, mặt đất, gravity | Vị trí/hướng nhân vật và trạng thái chuyển động | Đọc animation clip để đoán nút nào đang giữ. |
| **Animator** | Tốc độ thực, trạng thái grounded/nhảy | Pose, trạng thái và blend animation | Điều khiển cùng Transform root nếu motor đã sở hữu chuyển động. |
| **Camera** | Follow target, Look input | Transform camera hoặc camera rig | Ghi ngược vị trí Player để “đuổi theo” camera. |
| **Feedback** | Các sự kiện đúng thời điểm | Âm thanh bước chân, VFX, rung tay cầm, HUD | Tạo sự kiện lặp vô hạn mỗi frame vì không có điều kiện. |

Quy tắc trọng tâm: **Input biểu thị ý định, motor tạo kết quả, Animator phản ánh kết quả, camera trình bày kết quả.** Giữ dòng dữ liệu rõ ràng giúp chỉnh cảm giác mà không gây cạnh tranh giữa nhiều script.

### 2.1. Chọn nguồn chuyển động

Có ba lựa chọn phổ biến trong Unity:

- **`CharacterController`**: thuận tiện cho nhân vật third-person/first-person điều khiển kiểu arcade; `Move` xử lý va chạm của capsule, nhưng **không tự áp trọng lực**. Đọc input và gọi `Move` thường ở `Update`, nhân với `Time.deltaTime`.
- **`Rigidbody` dynamic**: phù hợp chuyển động dựa trên vật lý, lực/va chạm có ý nghĩa gameplay; đọc input trong `Update` hoặc Input Action callback và áp vật lý trong `FixedUpdate`.
- **Animator root motion**: animation cung cấp delta vị trí/xoay; phù hợp những chuyển động điều khiển bằng clip, ví dụ đòn đánh có dịch chuyển hoặc hành động đặc biệt. Cần một nơi xử lý `OnAnimatorMove`/motor, không để animation và script cùng nhân đôi chuyển động.

**Bài thực hành chọn `CharacterController` + animation in-place:** motor duy nhất quyết định vị trí root; Animator chỉ tạo pose. Vì vậy **tắt Apply Root Motion** trên Animator trong ví dụ này. Không thêm Rigidbody dynamic lên cùng Player để mong hai hệ thống đồng thời giải quyết chuyển động.

### 2.2. Nhịp cập nhật cần nhất quán

| Giai đoạn | Công việc của bài mẫu | Lý do |
| --- | --- | --- |
| `Update` | Đọc Input Action, tính hướng camera-relative, gọi `CharacterController.Move`, cập nhật tham số Animator | CharacterController và input khung hình phù hợp vòng lặp hiển thị. |
| Animator (Normal update mode) | Đánh giá blend/pose theo frame | Phối hợp với gameplay theo frame. |
| `LateUpdate` | Đọc Look input, cập nhật camera follow/orbit sau khi nhân vật đã di chuyển | Giảm camera trễ một frame khi theo target. |
| `FixedUpdate` | **Không dùng trong motor mẫu** | Dành cho mô phỏng Rigidbody dynamic nếu chọn mô hình vật lý thay thế. |

Thứ tự callback của nhiều script trong cùng một pha **không mặc định là thứ tự bạn mong muốn**. Đừng viết hai camera controller cùng chỉnh Main Camera hoặc hai motor cùng chỉnh Player. Nếu hệ thống phức tạp cần thứ tự chặt, xem cách tổ chức ownership và Script Execution Order có kiểm soát; không dùng thứ tự tùy tiện để chữa kiến trúc cạnh tranh.

## 3. Thiết kế Input Actions theo “ý định”, không theo phím

Tạo Input Actions asset `ThirdPersonControls.inputactions`, action map `Gameplay`:

| Action | Action Type / Expected Control | Binding bàn phím/chuột | Binding gamepad |
| --- | --- | --- | --- |
| `Move` | **Value / Vector2** | 2D Vector composite: W/A/S/D | `<Gamepad>/leftStick` |
| `Look` | **Value / Vector2** | `<Mouse>/delta` | `<Gamepad>/rightStick` |
| `Jump` | **Button** | `<Keyboard>/space` | `<Gamepad>/buttonSouth` |
| `Sprint` | **Button** | `<Keyboard>/leftShift` | `<Gamepad>/leftShoulder` |

Khai báo control schemes `KeyboardMouse` (Keyboard + Mouse) và `Gamepad` tương ứng nếu muốn dùng `PlayerInput` tự chọn/pair thiết bị. Tên Action Map và Action trong asset phải **khớp chính xác** code tìm action.

Điều cần lưu ý:

- `Move` là **ý định theo 2 chiều**: x = trái/phải, y = tiến/lùi; không phải tọa độ world.
- Composite bàn phím có thể nhận `(1, 1)` khi đi chéo. Dùng `Vector2.ClampMagnitude(input, 1f)` để không nhanh gấp \(\sqrt{2}\) lần.
- `Jump` là **sự kiện nhấn một lần**; `Sprint` là **trạng thái giữ nút**.
- `Look` từ chuột thường là **delta di chuyển trong frame**, còn right stick thường là **độ lệch cần diễn giải thành tốc độ xoay**. Không áp cùng quy tắc nhân `deltaTime` cho hai nguồn khi chưa chuẩn hóa đơn vị.
- Có thể dùng deadzone/processor cho stick để tránh camera hoặc nhân vật trôi do drift; không áp deadzone lớn cho delta chuột theo thói quen.

Trong scene, gắn `PlayerInput` lên Player, chọn **Actions = ThirdPersonControls** và **Default Action Map = Gameplay**. Hai script mẫu đọc các action qua **`playerInput.actions`**, tức bản actions đang được PlayerInput quản lý. Điều này tránh tình huống menu hoặc gameplay sửa một bản InputActionAsset khác với bản đang điều khiển nhân vật.

> Trước khi biên dịch, cài **Input System** trong Package Manager và chọn **Active Input Handling** tương thích. Ví dụ không dùng `Input.GetAxis`/`Input.GetKeyDown` của Input Manager cũ.

## 4. Hướng di chuyển dựa trên camera

Khi người chơi nhấn W, phần lớn game third-person muốn nhân vật đi **theo hướng camera đang nhìn trên mặt phẳng nền**, không nhất thiết đi theo trục Z cố định.

Giả sử camera quay 90° quanh Player: nhấn W vẫn có nghĩa là đi về phía trước **trên màn hình**. Ta lấy forward của camera, **loại thành phần Y**, rồi tạo trục right vuông góc:

```csharp
Vector3 forward = Vector3.ProjectOnPlane(
    cameraTransform.forward, Vector3.up
).normalized;

Vector3 right = Vector3.Cross(Vector3.up, forward);

Vector3 desiredDirection =
    right * moveInput.x + forward * moveInput.y;

desiredDirection = Vector3.ClampMagnitude(
    desiredDirection, 1f
);
```

Đoạn mã minh họa giả định `cameraTransform` và `moveInput` đã hợp lệ. Nếu camera nhìn gần như thẳng đứng, vector forward chiếu xuống mặt phẳng có thể gần bằng 0; bộ điều khiển đầy đủ bên dưới có fallback để tránh normalize vector gần 0.

**Không lấy trực tiếp `cameraTransform.forward * speed`** khi camera đang nhìn xuống: nhân vật có thể nhận thành phần hướng lên/xuống do góc camera, trong khi gameplay chỉ muốn chạy ngang.

### 4.1. Gia tốc, giảm tốc và xoay nhân vật

Hai controller đều có tốc độ chạy tối đa 6 m/s nhưng khác game feel:

- Controller A đổi vận tốc ngang ngay từ 0 lên 6 m/s, xoay nhân vật lập tức: phản hồi rất nhạy, có thể thiếu cảm giác trọng lượng.
- Controller B tăng tốc tối đa 18 m/s², giảm tốc 24 m/s² và xoay mượt: có quán tính ngắn nhưng vẫn dừng nhanh.

Một cách điều chỉnh dễ hiểu:

```csharp
horizontalVelocity = Vector3.MoveTowards(
    horizontalVelocity,
    desiredVelocity,
    acceleration * Time.deltaTime
);

transform.rotation = Quaternion.Slerp(
    transform.rotation,
    Quaternion.LookRotation(horizontalVelocity.normalized),
    1f - Mathf.Exp(-turnSharpness * Time.deltaTime)
);
```

Đây là đoạn khái niệm đặt trong một motor có các field tương ứng và chỉ xoay khi vector vận tốc không gần 0. `MoveTowards` giới hạn độ thay đổi vận tốc theo frame; công thức mũ tạo **độ phản hồi xoay** có ý nghĩa ổn định hơn khi FPS thay đổi so với một hệ số lerp cố định cho mọi frame.

Với game hành động cần phản hồi tức thời, có thể đặt acceleration/deceleration rất cao. Với trò chơi thám hiểm, có thể cho nhân vật tăng tốc chậm hơn. **Không có một bộ thông số “đúng” cho mọi thể loại.**

## 5. Animator phải đọc trạng thái thực, không đoán theo nút

### 5.1. Blend Tree Idle–Walk–Run

Một Animator Controller đơn giản có thể sử dụng:

- Tham số **`MoveSpeed`** kiểu Float, chuẩn hóa từ 0 đến 1.
- Tham số **`Grounded`** kiểu Bool.
- Tham số **`Jump`** kiểu Trigger.

Tạo một **1D Blend Tree** với parameter `MoveSpeed`:

| Motion | Ngưỡng minh họa | Ý nghĩa |
| --- | ---: | --- |
| Idle | `0.0` | Đứng yên. |
| Walk | `0.58` | Đi bộ, tương ứng khoảng `3,5 / 6` trong ví dụ. |
| Run | `1.0` | Chạy nhanh. |

Nếu dùng ngưỡng thủ công, **tắt Automate Thresholds** trong Blend Tree và đặt các threshold trên. Các clip nên có hướng di chuyển/phong cách phù hợp, đặt Loop Time khi cần và xác định quy tắc chuyển Jump/Fall/Land riêng.

Vì motor dùng `CharacterController` và clip **in-place**, Animator không được tự kéo Transform root qua root motion. Trong Inspector của Animator, **bỏ chọn Apply Root Motion**. Nếu cần animation-driven attack/dodge, chuyển sang một cơ chế ownership chuyển động rõ ràng cho các trạng thái đó, thay vì bật root motion cho mọi clip rồi cộng thêm `CharacterController.Move`.

### 5.2. Lấy tốc độ sau va chạm

Nếu chỉ kiểm tra `moveInput.magnitude` để chọn Walk/Run, nhân vật có thể **chạy tại chỗ** khi người chơi giữ W nhưng bị tường cản. Đối với animation locomotion, nên xem tốc độ nhân vật **thực sự đạt được** sau di chuyển:

```csharp
Vector3 actualVelocity = controller.velocity;
actualVelocity.y = 0f;

float normalizedSpeed = Mathf.Clamp01(
    actualVelocity.magnitude / sprintSpeed
);

animator.SetFloat(
    "MoveSpeed",
    normalizedSpeed,
    0.12f,
    Time.deltaTime
);
```

Đoạn này giả định `controller` là `CharacterController`, `animator` hợp lệ và `sprintSpeed > 0`; mã đầy đủ có kiểm tra. Damping 0,12 s giúp transition của parameter mượt hơn, nhưng **nếu quá lớn**, chân nhân vật sẽ phản ứng trễ so với movement.

Tham số animation phản ánh chuyển động không đồng nghĩa clip sẽ luôn khớp tốc độ thế giới. Nếu Walk clip đi bộ tương đương 1,5 m/s nhưng motor chạy 3,5 m/s, chân có thể **trượt trên nền (foot sliding)**. Cần cân chỉnh clip, animation speed, blend tree hoặc chuyển cách điều khiển cho phù hợp.

### 5.3. Hạn chế dùng cả animator và motor điều khiển hướng

Có hai mô hình hợp lệ:

1. **Motor-driven:** motor xoay root theo hướng đi; Animator phát pose in-place. Đây là mô hình của bài.
2. **Animation-driven:** animation cung cấp delta root motion; một script xử lý delta đó và tương tác với controller/vật lý. Cần thiết kế thời điểm/va chạm riêng.

**Không trộn hai mô hình bằng cách vừa gọi Move theo tốc độ thế giới, vừa cho animation dịch root với cùng tốc độ.** Hiện tượng thường gặp là nhân vật đi nhanh bất thường, va chạm không đồng bộ hoặc bị “kéo ngược” sau một transition.

## 6. Camera cần theo thứ gì và cập nhật lúc nào?

### 6.1. Dùng CameraTarget ổn định

Trong prefab nhân vật, tạo Empty GameObject `CameraTarget` làm child của **Player root**, đặt localPosition ví dụ `(0, 1.6, 0)`. Camera theo dõi Transform này thay vì bám trực tiếp vào:

- **đầu hoặc bone có animation**: chuyển động bước chân có thể làm camera rung theo nhịp đầu.
- **nhân vật mesh con đang xoay/ngả**: camera vô tình nhận cả animation tilt.
- **tọa độ world hard-code**: không theo Player khi đổi scene/spawn.

CameraTarget nên được điều khiển bằng chuyển động root ổn định và offset có chủ đích. Với các trạng thái cúi người, leo trèo, ngắm bắn, có thể đổi offset mượt thông qua camera rig hoặc target riêng.

### 6.2. Camera follow và camera orbit khác nhau

- **Follow:** theo vị trí mục tiêu với khoảng cách/độ trễ nhất định.
- **Orbit:** xoay quanh mục tiêu bằng input `Look`, thường giới hạn góc pitch.
- **Aim/composition:** xác định mục tiêu nằm ở đâu trên khung hình, FOV, shoulder offset.
- **Collision avoidance:** tránh camera xuyên tường/đồ vật; không được giải quyết chỉ bằng Lerp.
- **Smoothing:** điều chỉnh lag có kiểm soát; quá nhiều smoothing ở cả target, camera và animation có thể khiến trò chơi “ì”.

Cập nhật camera **sau khi motor cập nhật nhân vật**, thường bằng `LateUpdate` với motor `Update`. Nếu nhân vật do Rigidbody dynamic điều khiển ở `FixedUpdate`, cân nhắc Rigidbody Interpolation hoặc hệ thống camera tương thích để tránh nhìn thấy chuyển động nấc theo timestep.

### 6.3. Cinemachine hay camera tự viết?

Nếu dự án cài **Cinemachine**, bạn có thể dùng virtual camera/`CinemachineCamera` và các module follow/orbit, damping, framing, collision tùy phiên bản. Cinemachine thường phù hợp khi game có nhiều chế độ góc nhìn, chuyển camera trong cutscene, tránh vật cản và blend chuyển cảnh.

Tên component có thể khác giữa **Cinemachine 2.x** và **3.x**; hãy đối chiếu đúng package đã cài. Với Cinemachine, camera thực tế thường do **Cinemachine Brain** điều khiển. **Đừng đồng thời gắn script camera ở mục 8 để chỉnh Transform Main Camera**, vì hai hệ thống sẽ tranh quyền điều khiển.

Bài thực hành dùng camera tự viết, không yêu cầu cài Cinemachine và dễ quan sát nguyên nhân của input/look smoothing. Cuối bài có hướng chuyển đổi sang Cinemachine.

## 7. Dựng scene thực hành

### 7.1. Bố cục

```text
ThirdPersonDemo
├── Environment
│   ├── Ground (Plane + Collider)
│   └── Wall (Cube + Collider)
├── Player
│   ├── CharacterController
│   ├── PlayerInput
│   ├── ThirdPersonMotor
│   ├── CameraTarget (Empty, localPosition 0,1.6,0)
│   └── Visual (model + Animator, nếu có)
└── Main Camera
    └── OrbitFollowCamera
```

Các bước:

1. Tạo scene 3D, lưu `Assets/Scenes/ThirdPersonDemo.unity`.
2. Tạo **Plane** ở y = 0, giữ Collider mặc định; tạo một Cube làm tường thử va chạm.
3. Tạo Empty GameObject `Player` tại `(0, 0, 0)`, gắn `CharacterController`. Đặt Height khoảng **2**, Radius **0,35**, Center **(0, 1, 0)**. Đảm bảo đáy capsule nằm trên Plane, không chôn dưới nền.
4. Thêm child `Visual` chứa một model nhân vật hoặc Capsule Mesh để quan sát. Nếu dùng model có Animator, gắn Animator trên child Visual và tạo Animator Controller ở mục 5.
5. Thêm child `CameraTarget` với localPosition `(0, 1.6, 0)`; không parent CameraTarget vào bone đang chạy animation.
6. Gắn `PlayerInput` lên Player, chọn asset `ThirdPersonControls`, Default Action Map `Gameplay`.
7. Gắn `ThirdPersonMotor` lên Player, nối field Camera Transform tới **Main Camera** và Animator tới component trên Visual (có thể để trống nếu chưa dùng animation).
8. Gắn `OrbitFollowCamera` lên **Main Camera**, gán Player Input của Player và Transform CameraTarget.
9. Đảm bảo chỉ có **một** camera controller. Không gắn Rigidbody dynamic vào Player; không bật Apply Root Motion trên Animator của bài thực hành.
10. Lưu scene, đợi Unity biên dịch hết lỗi rồi chạy Play.

Cấu hình camera ban đầu của ví dụ: khoảng cách **5 world units**, pitch **15°**, giới hạn pitch khoảng **-30° đến 65°**, smoothing follow 12. Đây là điểm xuất phát để thử, không phải bộ giá trị chuẩn mọi game.

## 8. Script 1 — Motor đọc input và điều khiển CharacterController

Tạo file **`Assets/Scripts/ThirdPersonMotor.cs`**:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(CharacterController))]
[RequireComponent(typeof(PlayerInput))]
public sealed class ThirdPersonMotor : MonoBehaviour
{
    [Header("References")]
    [SerializeField] private Transform cameraTransform;
    [SerializeField] private Animator animator;

    [Header("Horizontal motion")]
    [SerializeField, Min(0.1f)] private float walkSpeed = 3.5f;
    [SerializeField, Min(0.1f)] private float sprintSpeed = 6f;
    [SerializeField, Min(0f)] private float acceleration = 18f;
    [SerializeField, Min(0f)] private float deceleration = 24f;
    [SerializeField, Min(0f)] private float turnSharpness = 12f;

    [Header("Vertical motion")]
    [SerializeField, Min(0f)] private float jumpHeight = 1.3f;
    [SerializeField] private float gravity = -20f;

    [Header("Animation")]
    [SerializeField, Min(0f)] private float animationDamp = 0.12f;

    private CharacterController controller;
    private PlayerInput playerInput;
    private InputAction moveAction;
    private InputAction jumpAction;
    private InputAction sprintAction;

    private Vector3 horizontalVelocity;
    private float verticalSpeed;

    private void Awake()
    {
        controller = GetComponent<CharacterController>();
        playerInput = GetComponent<PlayerInput>();
    }

    private void Start()
    {
        if (cameraTransform == null ||
            playerInput == null ||
            playerInput.actions == null)
        {
            Debug.LogError(
                "ThirdPersonMotor: thiếu Camera hoặc PlayerInput.",
                this
            );
            enabled = false;
            return;
        }

        InputActionMap map =
            playerInput.actions.FindActionMap("Gameplay", false);

        if (map == null)
        {
            Debug.LogError("Không có action map Gameplay.", this);
            enabled = false;
            return;
        }

        moveAction = map.FindAction("Move", false);
        jumpAction = map.FindAction("Jump", false);
        sprintAction = map.FindAction("Sprint", false);

        if (moveAction == null ||
            jumpAction == null ||
            sprintAction == null ||
            gravity >= 0f)
        {
            Debug.LogError(
                "Thiếu Move/Jump/Sprint hoặc gravity phải âm.",
                this
            );
            enabled = false;
        }
    }

    private void Update()
    {
        if (moveAction == null ||
            jumpAction == null ||
            sprintAction == null)
        {
            return;
        }

        float dt = Time.deltaTime;
        if (dt <= 0f)
        {
            return;
        }

        Vector2 input = Vector2.ClampMagnitude(
            moveAction.ReadValue<Vector2>(), 1f
        );

        // Chiếu hướng camera xuống mặt phẳng ngang.
        Vector3 forward = Vector3.ProjectOnPlane(
            cameraTransform.forward, Vector3.up
        );

        if (forward.sqrMagnitude < 0.0001f)
        {
            forward = Vector3.ProjectOnPlane(
                transform.forward, Vector3.up
            );
        }

        forward.Normalize();
        Vector3 right = Vector3.Cross(Vector3.up, forward);
        Vector3 desiredDirection =
            right * input.x + forward * input.y;

        desiredDirection = Vector3.ClampMagnitude(
            desiredDirection, 1f
        );

        float speed = sprintAction.IsPressed()
            ? sprintSpeed
            : walkSpeed;

        Vector3 desiredVelocity = desiredDirection * speed;

        float rate = desiredVelocity.sqrMagnitude > 0.0001f
            ? acceleration
            : deceleration;

        horizontalVelocity = Vector3.MoveTowards(
            horizontalVelocity,
            desiredVelocity,
            rate * dt
        );

        // isGrounded phản ánh lần Move trước đó.
        bool wasGrounded = controller.isGrounded;
        if (wasGrounded && verticalSpeed < 0f)
        {
            verticalSpeed = -2f;
        }

        if (wasGrounded && jumpAction.WasPressedThisFrame())
        {
            verticalSpeed = Mathf.Sqrt(
                jumpHeight * -2f * gravity
            );

            if (animator != null)
            {
                animator.SetTrigger("Jump");
            }
        }

        verticalSpeed += gravity * dt;

        Vector3 delta =
            (horizontalVelocity + Vector3.up * verticalSpeed) * dt;

        CollisionFlags flags = controller.Move(delta);

        if ((flags & CollisionFlags.Below) != 0 &&
            verticalSpeed < 0f)
        {
            verticalSpeed = -2f;
        }
        else if ((flags & CollisionFlags.Above) != 0 &&
                 verticalSpeed > 0f)
        {
            verticalSpeed = 0f;
        }

        // Root luôn nhìn theo hướng chạy, không theo Look trực tiếp.
        if (horizontalVelocity.sqrMagnitude > 0.0025f)
        {
            Quaternion targetRotation = Quaternion.LookRotation(
                horizontalVelocity.normalized, Vector3.up
            );

            float blend = 1f - Mathf.Exp(
                -turnSharpness * dt
            );

            transform.rotation = Quaternion.Slerp(
                transform.rotation,
                targetRotation,
                blend
            );
        }

        UpdateAnimator(dt);
    }

    private void UpdateAnimator(float dt)
    {
        if (animator == null)
        {
            return;
        }

        Vector3 actualVelocity = controller.velocity;
        actualVelocity.y = 0f;

        float normalizedSpeed = Mathf.Clamp01(
            actualVelocity.magnitude / Mathf.Max(0.1f, sprintSpeed)
        );

        animator.SetFloat(
            "MoveSpeed",
            normalizedSpeed,
            animationDamp,
            dt
        );

        animator.SetBool(
            "Grounded",
            controller.isGrounded
        );
    }

    private void OnDisable()
    {
        horizontalVelocity = Vector3.zero;
        verticalSpeed = 0f;
    }
}
```

### 8.1. Vì sao code dùng cách này?

- **`PlayerInput.actions`**: lấy đúng các action đang gắn với người chơi; PlayerInput tự quản lý Action Map được kích hoạt. Không tạo bản action mới ở mỗi frame.
- **Camera-relative Move**: hướng W/A/S/D đổi theo yaw camera; chiếu xuống mặt phẳng để không chạy lên trời khi camera nghiêng.
- **Gia tốc/giảm tốc**: `MoveTowards` cho chuyển động có độ trễ nhỏ, không cần Rigidbody dynamic. Nếu muốn đổi hướng nhanh hơn, tăng `acceleration`.
- **Trọng lực**: `CharacterController.Move` không tự áp gravity, nên script duy trì `verticalSpeed` và đưa vào delta mỗi `Update`.
- **Nhảy**: dùng `WasPressedThisFrame`, chỉ kích hoạt khi grounded theo lần Move gần nhất; `jumpHeight` quyết định vận tốc khởi đầu theo phương trình vận tốc–độ cao lý tưởng.
- **Animator**: nhận `controller.velocity` **sau khi Move**, do đó tường cản chuyển động thì tốc độ animation có thể giảm thay vì luôn chạy tối đa.
- **Hướng nhân vật**: motor xoay root theo hướng đang di chuyển, camera orbit độc lập với hướng nhân vật. Đây là kiểu third-person tự do, không phải kiểu “camera khóa sau lưng”.
- **Không có FixedUpdate**: nhất quán với `CharacterController` và Animator Normal Update; nếu chuyển sang Rigidbody dynamic cần thiết kế lại nhịp cập nhật.

### 8.2. Giới hạn minh họa

Đây là motor cơ bản, chưa gồm **coyote time**, **jump buffering**, di chuyển theo mặt dốc phức tạp, moving platform, bám mép, trượt dốc, leo trèo, network prediction hay xử lý input khi mở menu. Nếu trò chơi yêu cầu những tính năng ấy, mở rộng bằng một state machine nhỏ và test riêng, không chất thêm điều kiện tùy tiện vào `Update`.

Trong ví dụ, `OnDisable` reset state để tránh mang vận tốc cũ khi component được bật lại. Khi muốn giữ vận tốc trong cutscene/pause, quy tắc reset phải được điều chỉnh theo gameplay.

## 9. Script 2 — Camera orbit và follow trong LateUpdate

Tạo file **`Assets/Scripts/OrbitFollowCamera.cs`**:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

public sealed class OrbitFollowCamera : MonoBehaviour
{
    [Header("References")]
    [SerializeField] private PlayerInput playerInput;
    [SerializeField] private Transform followTarget;

    [Header("Orbit")]
    [SerializeField, Min(0.1f)] private float distance = 5f;
    [SerializeField] private float initialPitch = 15f;
    [SerializeField] private float minPitch = -30f;
    [SerializeField] private float maxPitch = 65f;
    [SerializeField, Min(0f)] private float mouseDegreesPerPixel = 0.12f;
    [SerializeField, Min(0f)] private float stickDegreesPerSecond = 130f;

    [Header("Follow")]
    [SerializeField, Min(0f)] private float followSharpness = 12f;

    private InputAction lookAction;
    private Vector3 smoothedTarget;
    private float yaw;
    private float pitch;
    private bool initialized;

    private void Start()
    {
        if (followTarget == null ||
            playerInput == null ||
            playerInput.actions == null)
        {
            Debug.LogError(
                "OrbitFollowCamera: thiếu target hoặc PlayerInput.",
                this
            );
            enabled = false;
            return;
        }

        InputActionMap map =
            playerInput.actions.FindActionMap("Gameplay", false);

        lookAction = map != null
            ? map.FindAction("Look", false)
            : null;

        if (lookAction == null)
        {
            Debug.LogError("Không có Gameplay/Look.", this);
            enabled = false;
            return;
        }

        yaw = transform.eulerAngles.y;
        pitch = Mathf.Clamp(
            initialPitch, minPitch, maxPitch
        );

        smoothedTarget = followTarget.position;
        initialized = true;
    }

    private void LateUpdate()
    {
        if (followTarget == null || lookAction == null)
        {
            return;
        }

        float dt = Time.deltaTime;
        Vector2 look = lookAction.ReadValue<Vector2>();

        // Mouse delta là quãng di chuyển theo frame;
        // stick là trục cần đổi thành độ xoay/giây.
        bool fromMouse = lookAction.activeControl != null &&
                         lookAction.activeControl.device is Mouse;

        float factor = fromMouse
            ? mouseDegreesPerPixel
            : stickDegreesPerSecond * dt;

        yaw += look.x * factor;
        pitch = Mathf.Clamp(
            pitch - look.y * factor,
            minPitch,
            maxPitch
        );

        if (!initialized)
        {
            smoothedTarget = followTarget.position;
            initialized = true;
        }

        float followBlend = 1f - Mathf.Exp(
            -followSharpness * dt
        );

        smoothedTarget = Vector3.Lerp(
            smoothedTarget,
            followTarget.position,
            followBlend
        );

        Quaternion orbitRotation = Quaternion.Euler(
            pitch, yaw, 0f
        );

        Vector3 desiredPosition =
            smoothedTarget -
            orbitRotation * Vector3.forward * distance;

        transform.SetPositionAndRotation(
            desiredPosition,
            orbitRotation
        );
    }

    private void OnDisable()
    {
        initialized = false;
    }
}
```

### 9.1. Những điều camera thực hiện

- Đọc `Gameplay/Look` từ **cùng PlayerInput** đang điều khiển nhân vật.
- Xem delta chuột theo **độ trên pixel/delta unit**, không nhân `deltaTime` thêm. Với right stick, dùng **độ/giây × deltaTime**. Điều này giúp hai thiết bị có đơn vị được quản lý rõ ràng, nhưng người dùng vẫn cần điều chỉnh độ nhạy riêng.
- Tích lũy `yaw` quanh trục Y và giới hạn `pitch` để không lật camera qua đầu.
- Làm mượt vị trí target bằng hệ số phụ thuộc thời gian; khi followSharpness lớn, camera bám nhanh hơn.
- Đặt camera ở khoảng cách `distance` theo hướng ngược forward và dùng rotation orbit để nhìn vào vùng mục tiêu đã làm mượt.
- Chạy trong `LateUpdate`, sau chuyển động CharacterController trong `Update`.

**Giới hạn:** script chưa kiểm tra vật cản giữa nhân vật và camera. Khi Player đi sát tường, camera có thể xuyên tường hoặc bị che; trong game thật cần kiểm tra bằng `Physics.SphereCast` và điều chỉnh khoảng cách, hoặc dùng tính năng collision/occlusion của Cinemachine. Không nên kết luận game feel đạt chỉ dựa trên một scene trống.

### 9.2. Đặt camera khi đổi scene hoặc target

Một camera được giữ qua scene bằng `DontDestroyOnLoad` có thể mất reference tới Player cũ. Khi spawn Player mới, hệ thống sở hữu camera cần gán lại **PlayerInput** và **CameraTarget** đúng instance; không tìm tùy tiện `GameObject.Find("Player")` khi có nhiều người chơi hoặc clone.

Với prefab nhân vật, tham chiếu nội bộ root → CameraTarget có thể lưu cùng prefab; còn Main Camera của scene được gán trong Inspector ở scene hoặc truyền từ hệ thống spawn. Camera chỉ nên theo **một mục tiêu hiện hành** theo chính sách của game.

## 10. Chạy thử và điều chỉnh cảm giác điều khiển

### 10.1. Cấu hình kết nối

1. Gắn `ThirdPersonMotor` và `PlayerInput` trên Player; gán Main Camera vào field **Camera Transform**.
2. Gắn `OrbitFollowCamera` lên Main Camera; gán `Player Input` của Player và `CameraTarget`.
3. Trên `PlayerInput`, bảo đảm Action Map đang bật là **Gameplay**. Không mở UI menu khiến action map chuyển sang UI rồi mong Move/Look vẫn phản hồi.
4. Nếu chưa có animation, **để Animator field trống**; motor vẫn di chuyển được. Khi có Animator, tạo các parameter **MoveSpeed**, **Grounded**, **Jump** đúng kiểu và gán Controller.
5. Trên Animator chọn **Normal update mode** và tắt **Apply Root Motion** đối với các clip locomotion in-place.
6. Lưu scene; chạy Play, di chuyển W/A/S/D, giữ Shift để sprint, nhấn Space để jump và xoay góc nhìn bằng chuột hoặc right stick.

### 10.2. Test từng chức năng

| Bước | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| T1 | Nhấn W, camera nhìn dọc trục Z | Player tiến theo hướng trước trên mặt đất. |
| T2 | Quay camera khoảng 90°, nhấn W | Player đi theo hướng nhìn mới của camera trên mặt phẳng XZ. |
| T3 | Giữ W+D cùng lúc | Tốc độ không lớn hơn cùng một mức input với W đơn vì đã clamp vector. |
| T4 | Nhấn W rồi nhả | Player tăng tốc, giảm tốc theo thông số; camera theo sau không giật mạnh. |
| T5 | Giữ Shift + W | Player đạt tốc độ sprint, Animator blend về Run. |
| T6 | Nhấn Space khi grounded | Player nhảy một lần, rơi xuống, không tự nhảy lại khi giữ nút. |
| T7 | Giữ W để đi vào tường | CharacterController bị cản; animation Speed phản ánh chuyển động thực thay vì chỉ ý định. |
| T8 | Xoay Look bằng chuột | Camera thay góc nhanh theo mouse delta, không bị nhân thêm deltaTime. |
| T9 | Xoay Look bằng gamepad | Camera quay theo stick với tốc độ có đơn vị độ/giây; giảm drift bằng deadzone. |
| T10 | Tắt Follow Camera hoặc thay target | Không có script thứ hai tranh chỉnh Main Camera; reference thiếu phải được xử lý rõ. |

**Lưu ý về Jump:** nếu bạn nhấn Jump ngay khi đang rời mép, `controller.isGrounded` của lượt Move trước có thể đã false; ví dụ chưa có coyote time. Muốn hỗ trợ “nhảy muộn” hoặc “ấn sớm”, thêm bộ đếm thời gian và trạng thái riêng.

### 10.3. Bảng thử nghiệm tham số

Thay **một tham số mỗi lần**, chơi lại một đoạn đường giống nhau:

| Tham số | Giá trị khởi đầu | Tăng lên sẽ có xu hướng |
| --- | ---: | --- |
| `walkSpeed` | 3,5 m/s | Đi nhanh hơn khi không sprint. |
| `sprintSpeed` | 6 m/s | Sprint nhanh hơn; cần chỉnh thresholds animation cho khớp. |
| `acceleration` | 18 m/s² | Phản hồi nhanh hơn khi bắt đầu/đổi hướng. |
| `deceleration` | 24 m/s² | Dừng nhanh hơn khi nhả input. |
| `turnSharpness` | 12 | Root xoay nhanh hơn về hướng đi. |
| `animationDamp` | 0,12 s | Chuyển trạng thái tốc độ animation chậm/mượt hơn. |
| `mouseDegreesPerPixel` | 0,12 | Camera nhạy hơn với chuyển động chuột. |
| `stickDegreesPerSecond` | 130°/s | Camera xoay nhanh hơn khi giữ right stick. |
| `followSharpness` | 12 | Camera bám target sát hơn, ít trễ hơn. |
| `distance` | 5 units | Camera đứng xa nhân vật hơn; cảnh quan rộng hơn nhưng nhân vật nhỏ hơn. |

Một thứ tự điều chỉnh hợp lý: **đầu tiên là phản hồi input và hướng di chuyển**, sau đó **gia tốc/quay**, tiếp theo **animation**, cuối cùng **độ trễ camera/FOV và vật cản**. Nếu đổi tất cả cùng lúc, bạn khó biết tham số nào cải thiện hay làm xấu trải nghiệm.

### 10.4. Cảm giác mượt không đồng nghĩa nhiều smoothing

Có ít nhất ba nơi có thể gây trễ:

1. Gia tốc motor khiến nhân vật chờ trước khi đạt tốc độ.
2. Damping của Animator khiến chân bắt đầu chạy muộn.
3. Follow smoothing khiến camera giữ vị trí cũ trong khi Player đã đi.

Mỗi loại độ trễ có lý do riêng. Nếu tất cả cùng lớn, phản hồi tổng thể trở nên “nặng”. Đôi khi **giảm camera lag và Animator damping** hiệu quả hơn việc tăng moveSpeed. Với game cần thao tác chính xác, ưu tiên phản hồi đầu vào rõ ràng rồi thêm chuyển động mượt có kiểm soát.

## 11. Tăng chất lượng: animation event, camera collision và input buffering

### 11.1. Animation event cho âm thanh và VFX

Âm thanh bước chân nên xuất hiện tại điểm **bàn chân chạm nền trong clip**, không chỉ khi biến `MoveSpeed > 0` ở mọi frame. Có thể dùng **Animation Events** hoặc một state-based event có quy tắc; callback phát tiếng bước chân nhưng phải kiểm tra nhân vật có thực sự grounded và đang di chuyển.

Không gắn một audio source mới mỗi frame. Tái sử dụng `AudioSource` hoặc pool hiệu ứng nếu cần; phân tách logic “đang chạy” với sự kiện “chân vừa chạm đất”.

### 11.2. Giải quyết camera xuyên tường

Một camera theo sau ở khoảng cách 5 units có thể đi qua bức tường nằm giữa Player và camera. Hướng cải thiện:

- Xác định mục tiêu/pivot và vị trí camera mong muốn.
- Thực hiện `Physics.SphereCast` từ pivot về hướng camera để tìm vật cản thuộc LayerMask tương ứng.
- Giảm khoảng cách camera tới vị trí an toàn trước bề mặt va chạm; hồi lại khoảng cách có damping khi đường nhìn trống.
- Bỏ qua collider thuộc chính Player và các trigger không có ý nghĩa camera.
- Kiểm tra trường hợp camera gần tường, góc hẹp, địa hình nghiêng và chuyển cảnh.

Nếu dùng Cinemachine, chọn extension/module tránh vật cản phù hợp đúng phiên bản package thay vì tự viết cả hệ thống khi không cần.

### 11.3. Jump buffer và coyote time

Hai hỗ trợ phổ biến cho game platformer/action:

- **Coyote time:** cho phép nhảy trong một khoảng ngắn sau khi rời mép, ví dụ `0,1 s`.
- **Jump buffering:** ghi nhận cú nhấn Jump trước khi chạm đất trong khoảng ngắn, ví dụ `0,1 s`, rồi thực hiện khi grounded.

Cần lưu **thời điểm nhấn cuối cùng** và **thời điểm còn grounded gần nhất**, chỉ tiêu thụ jump một lần; không giữ một cờ Jump vô hạn. Các tính năng này thay đổi **cảm giác** mà không yêu cầu tăng độ cao hay tốc độ di chuyển.

Thời gian đo phải nhất quán theo gameplay: khi `Time.timeScale = 0`, bạn có thể muốn buffer dừng theo scaled time hoặc reset khi mở menu, tùy thiết kế.

## 12. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Nhấn W nhưng nhân vật đi sai hướng khi quay camera | Dùng world forward hoặc forward camera còn thành phần Y. | Chiếu forward xuống XZ, lấy right vuông góc và clamp input. |
| Đi chéo nhanh hơn đi thẳng | Không giới hạn độ dài vector (1,1). | Dùng `Vector2.ClampMagnitude(input, 1f)`. |
| Nhân vật chạy trong animation nhưng đứng im trước tường | Animator dựa vào input thay vì chuyển động thực. | Đo velocity sau `CharacterController.Move` rồi cập nhật parameter. |
| Nhân vật di chuyển nhanh gấp đôi hoặc trượt chân nặng | Animator root motion và script motor cùng dịch root. | Chọn một nguồn chuyển động; với bài mẫu tắt Apply Root Motion. |
| Camera giật theo bước chân | Theo head bone/visual có animation thay vì pivot ổn định. | Theo CameraTarget dưới root, không theo bone dao động. |
| Camera giật theo physics | Nhân vật dùng Rigidbody trong FixedUpdate nhưng camera render theo frame thiếu interpolation/thiết kế phù hợp. | Dùng Rigidbody Interpolation hoặc camera update phù hợp; không trộn Transform Update. |
| Camera bị xoay hai lần mỗi frame | Cinemachine và custom script cùng chỉnh Main Camera. | Chỉ để một hệ thống sở hữu camera. |
| Camera xoay theo chuột quá chậm khi FPS cao | Nhân `Mouse.delta` thêm `Time.deltaTime` không đúng đơn vị. | Với mouse delta theo frame, dùng độ nhạy riêng không nhân dt; stick tính theo độ/giây. |
| Gamepad khiến camera tự trôi | Right stick drift, deadzone chưa phù hợp. | Cấu hình processor/deadzone và kiểm tra active device. |
| Camera xuyên tường | Follow/orbit chỉ đặt transform, chưa kiểm tra occlusion. | SphereCast/LayerMask hoặc Cinemachine collision solution. |
| Input không phản hồi | Chưa cài Input System, PlayerInput thiếu Actions, Default Map không bật hoặc UI đã chuyển map. | Kiểm tra package, PlayerInput, map/action name và Console. |
| Jump không hoạt động dù nút đúng | `CharacterController.isGrounded` false tại thời điểm thử hoặc gravity/jumpHeight sai. | Kiểm tra collider, nền, trạng thái grounded; cân nhắc coyote time. |
| Player đứng sát nền nhưng bị trượt hoặc kẹt bậc | CharacterController Height/Center/Radius, Slope Limit, Step Offset, Skin Width không phù hợp. | Chỉnh hình capsule và thông số controller trên level thực. |
| Runtime FPS tụt khi nhiều NPC có camera/Animator | Quá nhiều Animator, rig, update, camera và script chạy mỗi frame. | Profiler trên thiết bị đích, culling/LOD/animation tối ưu và giới hạn update phù hợp. |

**Khi debug**, tắt tạm animation rồi test motor/camera; sau đó bật animation nhưng tắt root motion; cuối cùng thử va chạm và tinh chỉnh. Đổi từng thành phần giúp tìm ra nơi phát sinh giật hoặc sai hướng thay vì đoán.

## 13. Bài tập tự luyện

### Bài 1 — Hướng theo camera

Camera đang nhìn dọc trục +X trên mặt phẳng ngang. Người chơi nhấn W (input `(0,1)`). Motor cần đưa nhân vật theo trục nào trong world? Điều gì sai nếu code dùng `Vector3.forward` cố định?

### Bài 2 — Đồng bộ animation

Nhân vật có sprintSpeed = 6 m/s. Khi tường cản, velocity ngang thực chỉ còn 0,5 m/s dù người chơi giữ Sprint + W. Tính `MoveSpeed` đã chuẩn hóa theo tốc độ thực. Nếu dựa vào input và trạng thái Sprint thì animation sẽ sai ra sao?

### Bài 3 — Phân biệt nguồn Look

Hai người chơi có cùng độ nhạy số học “1” nhưng một dùng `<Mouse>/delta`, một dùng `<Gamepad>/rightStick`. Vì sao không nên nhân `Time.deltaTime` vào cả hai nguồn theo cùng một cách? Chọn đơn vị phù hợp để mỗi nguồn xoay camera nhất quán.

### Bài 4 — Chọn ownership

Một nhân vật dùng `CharacterController.Move` trong Update và Animator clip có Apply Root Motion. Khi chạy, vị trí nhân vật thay đổi nhiều hơn mong đợi; khi chạm tường, mesh giật. Hãy chỉ ra hai nguồn điều khiển xung đột và nêu một cách sửa cho motor-driven lẫn một cách tiếp cận cho animation-driven.

### Bài 5 — Điều chỉnh cảm giác

Người chơi phản ánh: “Nhấn phím đã chạy nhưng nhân vật chậm xoay, camera cứ trễ và chân bắt đầu chạy muộn.” Trong bảng tham số mục 10.3, bạn thử điều chỉnh **ba tham số nào trước**, mỗi lần chỉ đổi một giá trị? Dự đoán tác dụng và đề xuất cách kiểm chứng.

### Gợi ý tự đối chiếu

**Bài 1:** W nên dẫn đến hướng **+X world** vì đó là forward ngang của camera. `Vector3.forward` luôn trỏ +Z world, không phản ánh góc nhìn đã quay.

**Bài 2:** `0,5 / 6 ≈ 0,083`. Nếu chỉ đọc việc đang giữ Sprint thì Animator có thể chuyển sang Run gần 1 dù nhân vật bị tường cản, trông như chạy tại chỗ.

**Bài 3:** Mouse delta thường là lượng di chuyển trong frame; cộng `delta × độ nhạy` cho từng frame. Stick là vector điều khiển gần như không thứ nguyên; chuyển sang `độ/giây × deltaTime`. Tính theo nguồn control, đồng thời cho người chơi chỉnh độ nhạy riêng.

**Bài 4:** CharacterController.Move và root motion đều cố dịch root. Motor-driven: dùng animation in-place, tắt Apply Root Motion. Animation-driven: lấy delta từ Animator và chuyển qua một motor/CharacterController đúng cách, không đồng thời cộng thêm cùng vận tốc do input.

**Bài 5:** Tăng `turnSharpness` để root quay nhanh hơn; tăng `followSharpness` để camera bám sát hơn; giảm `animationDamp` để clip phản hồi sớm hơn. Dùng đoạn thử giống nhau, quan sát riêng hướng, camera và chân; tránh đổi cả ba cùng lúc.

## 14. Checklist trước khi hoàn thành tính năng

- [ ] Input Actions có **Move/Look/Jump/Sprint**, đúng type, binding và action map; `PlayerInput` đang dùng đúng bản actions.
- [ ] Vector Move được clamp, đổi sang hướng camera trên mặt phẳng ngang và không tạo tốc độ chéo quá lớn.
- [ ] Có **một hệ thống sở hữu chuyển động root**, không trộn CharacterController, Rigidbody dynamic và root motion tùy tiện.
- [ ] Gia tốc/giảm tốc, tốc độ quay và tốc độ sprint phù hợp cảm giác mục tiêu.
- [ ] Animator dùng trạng thái **sau khi di chuyển**, có tham số đúng tên/kiểu và clip in-place nếu motor-driven.
- [ ] Camera theo **pivot ổn định**, chạy sau motor, có độ nhạy chuột/stick và pitch clamp phù hợp.
- [ ] Chỉ một hệ thống điều khiển Main Camera; nếu dùng Cinemachine đã bỏ script camera tự viết.
- [ ] Đã kiểm tra camera occlusion, tường, dốc, bậc, va chạm, frame rate cao/thấp và đổi thiết bị nhập liệu.
- [ ] Jump có quy tắc grounded rõ ràng; nếu dùng coyote time/jump buffering thì được test riêng.
- [ ] Hiệu ứng âm thanh/animation event không phát lặp vô hạn và có owner tài nguyên rõ.
- [ ] Có test điều khiển thực tế bằng bàn phím, chuột và gamepad; dùng Profiler khi phát hành trên thiết bị đích.

**Kết luận:** cảm giác điều khiển tốt hình thành khi ý định đầu vào được chuyển thành chuyển động dễ dự đoán, animation phản ánh chuyển động thật và camera theo dõi ổn định mà không tạo thêm độ trễ khó chịu. Khi tách trách nhiệm Input System, motor, Animator và camera rõ ràng, bạn có thể tinh chỉnh gameplay Unity theo thể loại, đồng thời bảo trì scene, prefab, C#, hình ảnh, âm thanh và hiệu năng hiệu quả hơn.
