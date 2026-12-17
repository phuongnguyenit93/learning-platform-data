# Thiết kế camera bám, camera tự do và chuyển góc nhìn trong Unity

Camera không chỉ là một GameObject có thể nhìn thấy thế giới: nó quyết định người chơi quan sát nhân vật, đọc địa hình, nhận biết vật cản và chuyển từ gameplay sang hội thoại, ngắm bắn hoặc chế độ chụp ảnh. Camera bám cần theo mục tiêu mượt mà; camera tự do cần phản hồi input; còn hệ chuyển góc nhìn phải tránh hai bộ điều khiển cùng ghi vào một Transform, hai AudioListener hoạt động hoặc mất camera khi nhân vật respawn.

Bài thuộc chương **Nhân vật và camera** của module **GAME_UNITY** – xây dựng, lập trình và phát hành game bằng Unity với scene, GameObject/prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, tài nguyên và đánh giá hiệu năng trên thiết bị đích. Nội dung dùng các API Unity cơ bản để làm rõ nền tảng, sau đó giới thiệu khi nào nên chọn Cinemachine.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt camera **follow**, **orbit**, **free-fly** và camera theo sự kiện.
2. Chọn world/local offset, điểm ngắm, FOV, orthographic size và giới hạn xoay phù hợp.
3. Hiểu vai trò của `Update`, `FixedUpdate`, `LateUpdate` và nội suy Rigidbody trong hiện tượng camera giật.
4. Viết camera bám có làm mượt, giới hạn tốc độ quay và cơ chế snap khi teleport.
5. Viết camera tự do bay theo input và xoay bằng yaw/pitch.
6. Chuyển góc nhìn bằng controller có quyền sở hữu rõ ràng, tránh nhiều AudioListener.
7. Giải quyết tình huống camera bị tường che, thay target sau respawn và đổi scene.
8. Biết lợi ích/giới hạn của Cinemachine, tự kiểm thử và đo trên thiết bị thật.

~~~mermaid
flowchart TD
    I[Input của người chơi] --> G[Gameplay: Player Controller]
    G --> P[Player Transform / Camera Pivot]
    P --> F[Follow Camera Rig]
    I --> R[Free Camera Input / Rig]
    F --> M[Camera Mode Controller]
    R --> M
    M --> C[Camera đang render]
    M --> A[AudioListener và UI phù hợp]
~~~

**Nguyên tắc:** gameplay quyết định nhân vật đang ở đâu; camera quyết định nhìn từ đâu. Một **camera mode controller** chọn rig có quyền cập nhật góc nhìn thay vì để nhiều script tự tìm và tự thay đổi Main Camera.

## 2. Chọn loại camera theo tình huống

| Loại | Dữ liệu quyết định | Hành vi | Phù hợp với |
| --- | --- | --- | --- |
| **Follow** | Target Transform + offset | Đi theo Player, nhìn về điểm quan tâm | Đi cảnh, camera thứ ba |
| **Orbit** | Pivot + yaw/pitch + khoảng cách | Quay quanh target, giữ pivot trong khung hình | Xem nhân vật, khám phá |
| **Free-fly** | Input di chuyển và xoay | Bay độc lập, không cần target | Photo mode, debug, level editor |
| **Fixed/shot** | Pose được định trước | Giữ một khung hình hoặc chạy theo timeline | Hội thoại, cutscene |
| **Virtual camera** | Cấu hình follow/composition/blend | Brain chọn cách đặt Camera thật | Dự án dùng Cinemachine |

### World offset khác local offset

~~~csharp
Vector3 worldPosition =
    target.position + new Vector3(0f, 3f, -6f);

Vector3 localPosition =
    target.position + target.rotation * new Vector3(0f, 3f, -6f);
~~~

**World offset** ổn định theo hệ trục scene, thích hợp khi muốn camera ở cùng một phía thế giới dù Player đổi hướng. **Local offset** quay theo hướng của target, thuận tiện cho camera sau lưng nhưng có thể xoay giật theo animation hoặc rotation của Player.

Một nhân vật có mesh quay độc lập với Rigidbody root có thể cần một GameObject `CameraPivot` riêng ở độ cao vai. Không nên bám trực tiếp xương đầu đang rung mạnh nếu gameplay đòi hỏi khung hình ổn định.

## 3. Các khái niệm Camera và thứ tự cập nhật

`transform.position` và `transform.rotation` xác định pose của Camera. Với **Perspective Camera**, `fieldOfView` quyết định góc nhìn theo chiều dọc; với **Orthographic Camera**, `orthographicSize` quyết định nửa chiều cao khung nhìn tính theo đơn vị thế giới. `nearClipPlane` và `farClipPlane` giới hạn phần có thể được hiển thị; chúng không tự làm một bức tường trở nên trong suốt.

| Giai đoạn | Vai trò điển hình | Cảnh báo |
| --- | --- | --- |
| `Update` | Nhận input, cập nhật mục tiêu điều khiển | Đừng ép Transform của Rigidbody bất chấp mô phỏng vật lý |
| `FixedUpdate` | Điều khiển Rigidbody, xử lý physics | Có thể chạy 0, 1 hoặc nhiều bước trong một frame render |
| `LateUpdate` | Đọc vị trí Player mới và cập nhật camera | Chưa bảo đảm mọi script khác có thứ tự chạy như mong muốn |
| `OnEnable`/`OnDisable` | Kích hoạt rig và input; reset trạng thái cũ | Không để callback/input còn hoạt động khi rig bị tắt |

Nếu Player được di chuyển bằng `Rigidbody` trong `FixedUpdate`, camera chạy mỗi frame render có thể nhìn thấy các nấc vị trí không đều. **Rigidbody Interpolation** có thể giúp render mượt hơn; cần kiểm thử trên FPS thấp và cao thay vì chỉ chuyển camera sang `FixedUpdate`. Camera thường nên cập nhật **sau** hệ điều khiển nhân vật; `LateUpdate` là điểm khởi đầu thực dụng.

## 4. Xây dựng camera bám bằng SmoothDamp

Mẫu sau bám một target bằng **world offset**, nhìn về điểm ngắm gần phần thân trên. Nó chạy trên GameObject chứa component `Camera` và không trực tiếp sửa vị trí của Player.

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Camera))]
public sealed class FollowCamera : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField] private Vector3 worldOffset =
        new Vector3(0f, 3f, -6f);
    [SerializeField] private Vector3 aimOffset =
        new Vector3(0f, 1.5f, 0f);

    [SerializeField, Min(0.01f)] private float smoothTime = 0.2f;
    [SerializeField, Min(0f)] private float turnSpeed = 360f;

    private Vector3 smoothVelocity;
    private bool initialized;

    private void OnEnable()
    {
        initialized = false;
        smoothVelocity = Vector3.zero;
    }

    private void LateUpdate()
    {
        if (target == null)
            return;

        if (!initialized)
        {
            SnapToTarget();
            return;
        }

        Vector3 desiredPosition = target.position + worldOffset;

        transform.position = Vector3.SmoothDamp(
            transform.position,
            desiredPosition,
            ref smoothVelocity,
            smoothTime);

        Vector3 direction =
            target.position + aimOffset - transform.position;

        if (direction.sqrMagnitude > 0.0001f)
        {
            Quaternion desiredRotation =
                Quaternion.LookRotation(direction, Vector3.up);

            transform.rotation = Quaternion.RotateTowards(
                transform.rotation,
                desiredRotation,
                turnSpeed * Time.deltaTime);
        }
    }

    public void SetTarget(Transform newTarget)
    {
        target = newTarget;
        initialized = false;
        smoothVelocity = Vector3.zero;
    }

    public void SnapToTarget()
    {
        if (target == null)
            return;

        transform.position = target.position + worldOffset;
        smoothVelocity = Vector3.zero;

        Vector3 direction =
            target.position + aimOffset - transform.position;

        if (direction.sqrMagnitude > 0.0001f)
            transform.rotation =
                Quaternion.LookRotation(direction, Vector3.up);

        initialized = true;
    }
}
~~~

**Cách lắp:** tạo `FollowCameraRoot`, thêm Camera và `FollowCamera`; kéo Player hoặc CameraPivot vào trường `Target`. Thử các giá trị offset, smooth time và turn speed. `Vector3.SmoothDamp` làm mượt vị trí theo một khoảng thời gian đặc trưng, không bảo đảm “chính xác tới đích sau 0,2 giây”. `Quaternion.RotateTowards` dùng giới hạn **độ/giây**, nên nhân với `Time.deltaTime`.

### Snap khi dịch chuyển tức thời

Sau khi Player teleport từ đầu level đến checkpoint xa, nếu camera tiếp tục dùng vận tốc SmoothDamp cũ, khung hình có thể bay xuyên tường hoặc mất Player. Hãy gọi `SnapToTarget()` sau khi Player đổi vị trí tức thời. Khi một Player mới được spawn, gọi `SetTarget(newPlayerTransform)` để xóa reference cũ và cho camera snap ở lần cập nhật kế tiếp.

Mẫu này chưa xử lý vật cản che camera và chưa tự quay theo yaw của Player; các vấn đề đó được tách ra để dễ thử từng phần.

## 5. Camera orbit: quay quanh pivot

**Orbit** thường có ba tham số: yaw (ngang), pitch (dọc) và distance (khoảng cách). Tư duy toán học là giữ một pivot rồi đặt Camera trên một vector được quay:

\[
\mathbf p_{\mathrm{camera}} = \mathbf p_{\mathrm{pivot}} +
R(\mathrm{pitch},\mathrm{yaw})(0,0,-d)
\]

~~~csharp
Vector3 pivot = target.position + Vector3.up * 1.5f;
Quaternion orbit = Quaternion.Euler(pitch, yaw, 0f);
Vector3 desiredPosition =
    pivot + orbit * new Vector3(0f, 0f, -distance);

transform.position = desiredPosition;
transform.rotation =
    Quaternion.LookRotation(pivot - desiredPosition, Vector3.up);
~~~

Đây là **mảnh công thức**, không phải script độc lập: `target`, `pitch`, `yaw` và `distance` cần được cung cấp bởi controller. Khi dùng orbit thực tế:

- Kẹp pitch, ví dụ `[-65°, 75°]`, để tránh lật camera không chủ đích.
- Kẹp khoảng cách tối thiểu/tối đa khi zoom.
- Xác định camera có được đi xuyên địa hình hay phải thu khoảng cách khi gặp tường.
- Chọn đơn vị input: mouse delta thường là mức dịch chuyển con trỏ, stick analog thường là ý định quay theo **độ/giây**; không dùng một công thức thiếu kiểm soát cho cả hai.

**Orbit không phải free-fly:** orbit tiếp tục giữ target trong khung hình. Free-fly cho phép camera rời xa target và hướng đến bất kỳ vị trí nào.

## 6. Camera tự do: bay theo input và xoay yaw/pitch

Camera free-fly dưới đây chỉ nhận **giá trị đã xử lý** từ tầng input: vector di chuyển trong local space và delta góc tính bằng độ. Tách logic camera khỏi API đọc phím giúp có thể dùng Keyboard, Gamepad hoặc thao tác từ một công cụ debug khác.

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Camera))]
public sealed class FreeFlyCamera : MonoBehaviour
{
    [SerializeField, Min(0f)] private float moveSpeed = 8f;
    [SerializeField] private float minPitch = -85f;
    [SerializeField] private float maxPitch = 85f;

    private float yaw;
    private float pitch;
    private Vector3 localMove;
    private Vector2 lookDeltaDegrees;

    private void OnEnable()
    {
        Vector3 angles = transform.eulerAngles;
        yaw = angles.y;
        pitch = Mathf.DeltaAngle(0f, angles.x);

        localMove = Vector3.zero;
        lookDeltaDegrees = Vector2.zero;
    }

    public void SetMoveInput(Vector3 direction)
    {
        localMove = Vector3.ClampMagnitude(direction, 1f);
    }

    public void AddLookDegrees(Vector2 degrees)
    {
        lookDeltaDegrees += degrees;
    }

    private void LateUpdate()
    {
        yaw += lookDeltaDegrees.x;
        pitch = Mathf.Clamp(
            pitch - lookDeltaDegrees.y, minPitch, maxPitch);
        lookDeltaDegrees = Vector2.zero;

        transform.rotation = Quaternion.Euler(pitch, yaw, 0f);

        Vector3 worldMotion = transform.rotation * localMove;
        transform.position +=
            worldMotion * moveSpeed * Time.deltaTime;
    }

    private void OnDisable()
    {
        localMove = Vector3.zero;
        lookDeltaDegrees = Vector2.zero;
    }
}
~~~

Trong `SetMoveInput(new Vector3(x,y,z))`, X là đi ngang, Y bay lên/xuống, Z tiến/lùi. Vì sử dụng cả pitch khi chuyển sang world motion, camera nhìn lên và tiến tới sẽ **bay lên**; đây là hành vi phù hợp với camera debug. Nếu muốn tiến trên mặt phẳng XZ, chỉ dùng **yaw** cho vector di chuyển rồi xử lý lên/xuống riêng.

### Kết nối Input System

Nếu dùng package **Unity Input System**, bạn có thể tạo ba Input Actions: `Move` (Value/Vector2: WASD), `Elevate` (Value/Axis: Q/E dùng 1D Axis composite) và `MouseLook` (Pass Through/Vector2: `<Mouse>/delta`). Adapter sau nằm cùng GameObject với `FreeFlyCamera`.

~~~csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(FreeFlyCamera))]
public sealed class FreeCameraInput : MonoBehaviour
{
    [SerializeField] private InputActionReference move;
    [SerializeField] private InputActionReference elevate;
    [SerializeField] private InputActionReference mouseLook;
    [SerializeField, Min(0f)] private float degreesPerMouseUnit = 0.1f;

    private FreeFlyCamera rig;

    private void Awake()
    {
        rig = GetComponent<FreeFlyCamera>();
    }

    private void OnEnable()
    {
        if (move != null) move.action.Enable();
        if (elevate != null) elevate.action.Enable();
        if (mouseLook != null) mouseLook.action.Enable();
    }

    private void Update()
    {
        Vector2 planar = move != null
            ? move.action.ReadValue<Vector2>() : Vector2.zero;

        float height = elevate != null
            ? elevate.action.ReadValue<float>() : 0f;

        rig.SetMoveInput(
            new Vector3(planar.x, height, planar.y));

        if (mouseLook != null)
        {
            Vector2 delta = mouseLook.action.ReadValue<Vector2>();
            rig.AddLookDegrees(delta * degreesPerMouseUnit);
        }
    }

    private void OnDisable()
    {
        rig.SetMoveInput(Vector3.zero);

        if (move != null) move.action.Disable();
        if (elevate != null) elevate.action.Disable();
        if (mouseLook != null) mouseLook.action.Disable();
    }
}
~~~

**Điều kiện:** ví dụ giả định adapter là **chủ sở hữu duy nhất của ba action** này. Nếu `PlayerInput` hoặc input coordinator đã bật/tắt action maps, không để adapter tự Disable những action dùng chung. Khi hỗ trợ gamepad look, phải chuyển đổi tín hiệu stick theo tốc độ quay **độ/giây × deltaTime**; không coi nó tương đương mouse delta.

Khi camera phục vụ chế độ điều khiển bằng chuột trên desktop, có thể khóa con trỏ bằng `Cursor.lockState = CursorLockMode.Locked` khi mode bắt đầu, rồi trả `CursorLockMode.None` cùng `Cursor.visible = true` khi mở menu. Nên quản lý bằng **trạng thái UI/mode**, không ghi cursor state lại trong mọi frame.

## 7. Chuyển camera: hard cut và quyền sở hữu

Cách dễ hiểu cho dự án nhỏ: dùng hai GameObject camera riêng biệt, mỗi root có Camera + rig + AudioListener phù hợp; một controller **trên GameObject thứ ba luôn active** chọn root nào hoạt động.

~~~text
LevelRoot
├── Player
├── CameraModeController   (MonoBehaviour luôn active)
├── FollowCameraRoot       (Camera + FollowCamera + AudioListener)
└── FreeCameraRoot         (Camera + FreeFlyCamera
                            + FreeCameraInput + AudioListener)
~~~

### Ví dụ chuyển tức thời giữa hai góc nhìn

~~~csharp
using UnityEngine;

public sealed class CameraModeController : MonoBehaviour
{
    [SerializeField] private Camera followCamera;
    [SerializeField] private Camera freeCamera;
    [SerializeField] private FollowCamera followRig;

    private void Start()
    {
        ActivateFollow();
    }

    public void ActivateFollow()
    {
        if (!HasValidReferences())
            return;

        freeCamera.gameObject.SetActive(false);
        followCamera.gameObject.SetActive(true);
        followRig.SnapToTarget();
    }

    public void ActivateFree()
    {
        if (!HasValidReferences())
            return;

        // Giữ nguyên khung hình ngay khi chuyển mode.
        freeCamera.transform.SetPositionAndRotation(
            followCamera.transform.position,
            followCamera.transform.rotation);

        followCamera.gameObject.SetActive(false);
        freeCamera.gameObject.SetActive(true);
    }

    private bool HasValidReferences()
    {
        bool valid =
            followCamera != null &&
            freeCamera != null &&
            followRig != null &&
            followCamera != freeCamera &&
            followRig.gameObject == followCamera.gameObject;

        if (!valid)
            Debug.LogError("Sai cấu hình camera references.", this);

        return valid;
    }
}
~~~

**Thiết lập Inspector:** ban đầu bật FollowCameraRoot, tắt FreeCameraRoot. Gán ba trường của controller, đảm bảo script `FollowCamera` nằm trên GameObject của follow Camera. Nút/input action `SwitchView` có thể gọi `ActivateFree()` hoặc `ActivateFollow()` dựa trên trạng thái hiện tại.

Khi sang Free, controller **sao chép pose trước** khi bật FreeCameraRoot, vì `FreeFlyCamera.OnEnable` cần đọc yaw/pitch từ rotation đã đặt. Khi về Follow, `SnapToTarget` hủy độ trễ làm mượt từ một vị trí có thể ở rất xa Player.

### Những gì cần quản lý ngoài vị trí

- **AudioListener:** tránh có hai listener cùng hoạt động. Nếu scene có listener cố định riêng, không nhất thiết gắn một listener trên mỗi Camera; chỉ cần đúng một listener theo thiết kế âm thanh.
- **Input:** root không hoạt động phải ngừng đọc/đăng ký input; khi quay lại không để lại vector bay của lần trước.
- **UI:** Canvas chế độ **Screen Space - Camera** cần tham chiếu camera render phù hợp; Screen Space - Overlay thường không phụ thuộc vào camera render chính.
- **Render:** với minimap, split-screen, portal hay URP camera stacking, nhiều camera cùng render có thể là chủ đích. Mẫu này áp dụng **hai góc nhìn thay thế nhau**, không phải kiến trúc đa camera nói chung.
- **Vòng đời:** không đặt controller trên một camera root bị tắt; cũng không đặt Player trong camera root nếu chỉ định vô hiệu hóa camera.

## 8. Chuyển mượt bằng blend

Hard cut là việc đổi Camera tức thời. Với hội thoại hoặc cutscene, người chơi có thể cần **blend** trong 0,4–1 giây thay vì nhảy góc nhìn.

Có hai chiến lược phổ biến:

1. **Một Camera đầu ra** được controller nội suy từ pose ban đầu tới pose đích, còn các rig chỉ cung cấp pose tham chiếu.
2. **Cinemachine Brain** chọn và blend giữa các cấu hình camera ảo.

Ví dụ công thức cho một camera đầu ra:

~~~csharp
float progress = Mathf.Clamp01(elapsed / duration);
float t = Mathf.SmoothStep(0f, 1f, progress);

outputCamera.transform.SetPositionAndRotation(
    Vector3.Lerp(startPosition, endPosition, t),
    Quaternion.Slerp(startRotation, endRotation, t));
~~~

Đây là **đoạn thuật toán minh họa**, không phải file script đầy đủ. `duration` phải lớn hơn 0 và camera output cần **một owner duy nhất trong thời gian blend**. Nếu target đang di chuyển, pose đích có thể cần được cập nhật mỗi frame; nếu target bị hủy, cần hướng xử lý dự phòng.

Không vừa chạy `FollowCamera.LateUpdate`, vừa chạy `FreeFlyCamera.LateUpdate` và vừa gọi blend lên **cùng Camera Transform**: các hệ thống sẽ tranh nhau ghi, gây rung và kết quả phụ thuộc thứ tự callback.

## 9. Camera va vào tường: occlusion và collision

Camera bám có thể đặt ở phía bên kia bức tường dù Player vẫn đang đứng trước tường. Giải pháp cơ bản là giải quyết **đường từ điểm nhìn (pivot) tới vị trí camera mong muốn**.

~~~mermaid
flowchart LR
    A[Pivot gần Player] --> B[Desired Camera Position]
    B --> C{SphereCast có gặp obstacle?}
    C -- Không --> D[Dùng vị trí mong muốn]
    C -- Có --> E[Thu Camera về trước vật cản]
    E --> F[Kiểm tra near clip / góc hẹp]
~~~

### Bộ giải SphereCast tối giản

~~~csharp
using UnityEngine;

public sealed class CameraOcclusionSolver : MonoBehaviour
{
    [SerializeField] private LayerMask obstacleLayers;
    [SerializeField, Min(0.01f)] private float radius = 0.25f;
    [SerializeField, Min(0f)] private float padding = 0.1f;

    public Vector3 Resolve(Vector3 pivot, Vector3 desiredPosition)
    {
        Vector3 path = desiredPosition - pivot;
        float maxDistance = path.magnitude;

        if (maxDistance <= 0.0001f)
            return desiredPosition;

        Vector3 direction = path / maxDistance;

        if (Physics.SphereCast(
            pivot, radius, direction,
            out RaycastHit hit, maxDistance,
            obstacleLayers,
            QueryTriggerInteraction.Ignore))
        {
            float allowed = Mathf.Clamp(
                hit.distance - padding, 0f, maxDistance);

            return pivot + direction * allowed;
        }

        return desiredPosition;
    }
}
~~~

Gắn script vào camera rig hoặc manager; gọi `Resolve(pivot, desiredPosition)` ở pha đặt camera và dùng kết quả làm **vị trí cuối cùng**. Chọn mask chỉ gồm layer `CameraObstacle`/`World`, không gồm collider của Player. Nếu làm mượt vị trí, nhớ kiểm tra va chạm **sau bước làm mượt**, tránh việc nội suy chạy qua tường.

**Giới hạn của SphereCast:** không phát hiện đầy đủ collider mà điểm xuất phát đã nằm **bên trong**, camera có thể chạm vật qua mặt phẳng near clip dù tâm camera còn cách tường, và góc tường rất hẹp có thể cần xử lý thêm. Khi pivot nằm sát/trong collider, phải thiết kế biện pháp như kiểm tra overlap hoặc vị trí pivot dự phòng. Với cây cối/vật trang trí, đôi khi làm mờ vật che tốt hơn liên tục đẩy camera về sát Player.

## 10. Respawn, teleport, pause và chuyển scene

| Tình huống | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Player teleport xa | SmoothDamp kéo camera từ chỗ cũ qua vật cản | Gọi `SnapToTarget` sau teleport |
| Player bị hủy và spawn lại | Follow giữ reference tới object đã destroy | `PlayerSpawner`/`LevelRoot` gọi `SetTarget(newPlayer)` |
| Load scene mới | Camera `DontDestroyOnLoad` giữ Player/camera pivot cũ | Ngắt reference, cấp target mới sau khi scene sẵn sàng |
| TimeScale bằng 0 | Di chuyển camera dùng scaled deltaTime không tiến | Chọn dừng theo pause hay dùng `Time.unscaledDeltaTime` có chủ đích |
| Mở UI hoặc cutscene | Input gameplay vẫn quay/bay camera | Mode controller khóa rig gameplay, bật context input phù hợp |
| Tắt/bật camera root | Script/input cũ vẫn ảnh hưởng góc nhìn | Reset state trong `OnDisable` và chỉ bật một owner |

**Reference không đồng nghĩa quyền sở hữu.** Camera follow có thể đọc Transform của Player nhưng không quyết định khi nào Player bị hủy. Hệ sinh Player hoặc GameSession nên **cấp lại target**. Tránh gọi `FindWithTag("Player")` mỗi frame làm giải pháp chính, vì dễ bắt nhầm Player inactive hoặc thất bại khi scene đang tải.

Khi game pause bằng `Time.timeScale = 0f`, `Update` và input không nhất thiết ngừng, nhưng `Time.deltaTime` scaled bằng 0. Camera free-fly phục vụ photo mode có thể dùng **unscaledDeltaTime** nếu thiết kế yêu cầu vẫn bay lúc pause; camera follow gameplay có thể cố ý đứng yên. Không đổi cả hai một cách máy móc.

## 11. Cinemachine: khi nào nên thay camera viết tay?

**Cinemachine** cung cấp hệ thống điều khiển shot, target tracking, framing, damping và blending. Nó hữu ích khi game có nhiều camera theo tình huống hoặc muốn designer chỉnh shot trực tiếp trong Editor.

| Camera viết tay | Cinemachine |
| --- | --- |
| Ít thành phần, dễ theo dõi toán học, tự quyết định hành vi | Có sẵn quy tắc tracking, composition và blend |
| Chủ động xử lý raycast, occlusion, teleport và input | Có các component/extension phục vụ các nhu cầu trên tùy phiên bản |
| Hợp prototype ngắn hoặc camera cực kỳ đặc thù | Hợp nhiều shot/cutscene và workflow nhiều designer |
| Bạn trực tiếp đặt Camera Transform | Brain điều phối **Camera thật** từ các camera ảo |

Một mô hình thường gặp:

- **Camera thật** gắn **Cinemachine Brain**, là nơi render và thường đặt AudioListener.
- **Camera ảo** mô tả shot, mục tiêu theo dõi, look-at hoặc composition.
- Brain chọn/blend shot theo priority và cấu hình chuyển cảnh.

**Tên component thay đổi theo phiên bản:** Cinemachine 2.x thường dùng **Cinemachine Virtual Camera**, trong khi 3.x dùng **CinemachineCamera**. Hãy xem đúng tài liệu/giao diện của package trong dự án. Không để một script camera tự viết điều khiển Transform Camera thật đồng thời với Brain; nếu muốn thêm rung, target offset hay hiệu ứng, nên tích hợp theo hệ thống mà dự án đã chọn.

## 12. Camera 2D: orthographic, biên và pixel art

Với game 2D trên mặt phẳng XY, camera thường nhìn theo hướng +Z và giữ Z âm, ví dụ -10. Camera bám chỉ cần điều chỉnh X/Y, tránh xoay theo Sprite nếu game không chủ đích có camera roll.

~~~csharp
// Đoạn mã rút gọn trong MonoBehaviour có
// Transform player và Vector3 followVelocity.
Vector3 desired = new Vector3(
    player.position.x,
    player.position.y + 1f,
    -10f);

transform.position = Vector3.SmoothDamp(
    transform.position, desired,
    ref followVelocity, 0.2f);
~~~

Đối với Orthographic, zoom qua `Camera.orthographicSize`, không phải `fieldOfView`. Tùy thiết kế có thể bổ sung:

- **Dead zone:** Player di chuyển một đoạn trong khung hình trước khi camera bắt đầu bám.
- **Look-ahead:** camera dẫn trước hướng chạy để thấy chướng ngại.
- **Camera bounds:** kẹp khung hình theo giới hạn level, có xét aspect ratio và kích thước viewport; nếu level nhỏ hơn viewport phải quy định cách căn giữa.
- **Pixel Perfect:** kiểm tra rung sub-pixel khi kết hợp smoothing và pixel-art rendering.

Các phần mềm camera 2D như Cinemachine cũng hữu ích cho dead zones và confiner, nhưng cần kiểm tra package đúng phiên bản và khung nhìn thực trong build.

## 13. Lỗi thường gặp và cách kiểm chứng

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Camera rung khi Player dùng Rigidbody | Update/FixedUpdate/interpolation không phối hợp | Follow trong LateUpdate; thử Rigidbody Interpolation |
| Camera bay dài sau teleport | Vận tốc SmoothDamp còn từ trạng thái cũ | `SnapToTarget` và reset velocity |
| Camera xoay vòng khi Player đổi hướng | Đang dùng local offset dù muốn góc world cố định | Chọn world/local offset theo thiết kế |
| Camera đi xuyên tường | Thiếu collision query hoặc sai mask | Giải occlusion với SphereCast/Raycast |
| Camera bị ép sát Player | SphereCast trúng chính collider Player | Bỏ layer Player khỏi obstacle mask |
| Không còn camera sau respawn | Target cũ đã bị destroy | Cấp lại target từ Spawner |
| Có hai cảnh báo AudioListener | Nhiều camera root cùng active | Chỉ một listener chính hoạt động |
| Đổi mode nhưng Free vẫn nhận input | Input Action/rig chưa bị tắt | Phân quyền owner; OnDisable dọn input |
| Canvas mất khi đổi view | Screen Space - Camera tham chiếu camera cũ | Cập nhật camera UI hoặc dùng mode UI phù hợp |
| Camera free không bay khi pause | Dùng `Time.deltaTime` scaled | Dùng unscaledDeltaTime nếu yêu cầu |
| FOV/zoom gây khó chịu | Thay giá trị quá nhanh hoặc FOV bị lẫn với khoảng cách | Giới hạn, blend nhẹ và thử nhiều màn hình |
| Tốn CPU/GPU vì camera | Nhiều Camera render, post-processing/query đắt | Tắt camera không dùng, kiểm tra Profiler |

### Những gì cần đo

1. **Frame time và độ rung** khi Player chạy, nhảy, xoay 180° hoặc camera đổi mode.
2. **Rendering time/GPU** khi có nhiều Camera, post-processing và các culling mask khác nhau.
3. **Physics query cost** nếu SphereCast/Overlap được gọi nhiều lần cho camera.
4. **GC allocations** khi đổi mode hoặc cập nhật camera liên tục.
5. Độ chính xác trên màn hình tỷ lệ khác nhau, gamepad/chuột/cảm ứng và **bản build trên thiết bị đích**.

Không có một smoothTime, distance hoặc FOV “chuẩn” cho mọi game. Giá trị tốt phụ thuộc tốc độ nhân vật, kích thước scene, địa hình, thiết bị và cảm giác chơi.

## 14. Bài thực hành: Follow → Free → Follow

**Bối cảnh:** tạo scene 3D có Player di chuyển trên mặt phẳng XZ, hai bức tường, FollowCameraRoot, FreeCameraRoot và bộ chuyển chế độ. Khi đổi view, người chơi có thể bay tự do; khi quay lại, camera trở về Player.

### Dữ kiện yêu cầu

| Hạng mục | Cấu hình cho bài tập |
| --- | --- |
| Follow | Offset `(0,3,-6)`, aim offset `(0,1.5,0)`, smoothTime `0,2s` |
| Free-fly | Tốc độ `8 units/s`, pitch `-85° đến +85°` |
| Camera switch | Mặc định Follow, dùng một input/nút `SwitchView` |
| Vật cản | Tường có Collider, layer `CameraObstacle` |
| Occlusion | SphereCast radius `0,25`, padding `0,1` |
| Input | WASD/QE và chuột cho chế độ free |
| Respawn | Player mới thay thế Player cũ; camera phải được cấp target mới |

### Các bước

1. Tạo Player và controller di chuyển theo luật game, đặt CameraPivot nếu cần. Tạo hai tường có Collider.
2. Gắn `FollowCamera` lên Camera root thứ nhất; gán Player, thử offset và smoothTime.
3. Tạo Camera root thứ hai và gắn `FreeFlyCamera`, `FreeCameraInput`. Đặt root này inactive; tạo các Input Actions cần thiết.
4. Gắn `CameraModeController` lên một GameObject khác. Liên kết references và dùng một nút để chuyển mode.
5. Khi chuyển sang Free, xác nhận camera giữ nguyên khung hình ở thời điểm chuyển. Di chuyển và xoay, sau đó chuyển về Follow; kiểm tra camera snap về Player.
6. Đặt hai tường vào layer CameraObstacle. Tích hợp `CameraOcclusionSolver.Resolve` vào bước cuối của camera follow/orbit và kiểm tra lúc đứng sát góc tường.
7. Teleport Player xa, gọi `SnapToTarget`; so sánh với trường hợp không gọi để thấy ảnh hưởng của smoothing cũ.
8. Destroy Player, spawn Player mới, gọi `SetTarget` từ nơi sở hữu Player; xác nhận không có lỗi tham chiếu.
9. Pause bằng `Time.timeScale=0`, ghi lại hành vi Follow và Free; quyết định có cần unscaled time hay không.
10. Build game và đo rendering/physics/frame time trên thiết bị mục tiêu.

### Bảng tự đối chiếu

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Player di chuyển | Follow bám với độ trễ mượt có chủ đích |
| Player quay tại chỗ | World offset không quay theo Player |
| Follow → Free | Không nhảy sang tọa độ camera cũ |
| WASD/QE/Mouse | Bay và nhìn theo input; pitch được kẹp |
| Free → Follow | Camera quay về Player, không còn input Free tác động |
| Hai camera roots | Không có hai AudioListener chính cùng active |
| Vật cản che camera | Camera thu vào theo mask và policy phù hợp |
| Teleport Player | Follow không kéo dài từ vị trí cũ |
| Spawn Player mới | Target hợp lệ, không gọi object bị destroy |
| Pause và build | Hành vi đúng theo quy tắc, không giật bất thường |

## 15. Câu hỏi ôn tập

1. Camera follow dùng world offset và local offset khác nhau thế nào khi Player quay 180°?
2. Vì sao `LateUpdate` thường phù hợp đặt Camera nhưng vẫn cần xem xét Rigidbody Interpolation?
3. `Vector3.SmoothDamp` và `Quaternion.RotateTowards` kiểm soát những đại lượng nào?
4. Vì sao phải reset smoothing khi teleport hoặc respawn?
5. Orbit giữ ràng buộc gì mà Free-fly không giữ?
6. Vì sao mouse delta và gamepad right stick không nên dùng cùng công thức chuyển độ/giây một cách máy móc?
7. Trong hệ hai Camera thật, controller cần quản lý những gì ngoài Camera component?
8. `SphereCast` giải quyết vấn đề camera nào và thất bại ở trường hợp nào?
9. Hard cut và blend khác nhau thế nào về quyền điều khiển Transform?
10. Cinemachine Brain và camera ảo có vai trò gì? Vì sao không nên điều khiển Camera thật đồng thời với Brain?
11. Trong camera Orthographic 2D, dùng thuộc tính nào để zoom và vì sao nên giữ trục Z ổn định?
12. Bạn phải kiểm tra gì trên bản build trước khi kết luận camera đủ ổn định để phát hành?

**Kết luận:** Camera là một **hệ điều khiển có mục tiêu, thời điểm cập nhật và quyền sở hữu rõ ràng**. Camera bám phải xử lý smoothing, teleport và target mới; camera tự do phải nhận input theo đơn vị nhất quán; bộ chuyển mode quản lý camera, âm thanh, UI và vòng đời. Khi cần nhiều shot hoặc blend phức tạp, Cinemachine là lựa chọn đáng cân nhắc, nhưng nguyên tắc về quyền sở hữu và kiểm chứng hiệu năng vẫn giữ nguyên.

