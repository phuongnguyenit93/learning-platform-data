# Thiết kế rung camera, zoom và phản hồi chuyển động

## 1. Camera là một phần của cảm giác điều khiển

Trong một game Unity, camera không chỉ quyết định phần nào của Scene hiện trên màn hình. Camera có thể **dẫn mắt người chơi**, thông báo mức độ va chạm và nhấn mạnh hành động: lướt theo nhân vật khi chạy, nhìn xa hơn về hướng sắp di chuyển, rung nhẹ khi tiếp đất, rung mạnh hơn khi nổ lớn hoặc zoom gần trong khoảnh khắc ngắm bắn.

Những phản hồi này cần đủ rõ nhưng không làm người chơi mất phương hướng. Nếu một script vừa bám theo Player vừa cộng vị trí rung trực tiếp vào Camera mỗi frame, sai số có thể tích lũy khiến camera trôi khỏi mục tiêu. Nếu tăng zoom khi Player nhận sát thương mà không trả về mức mặc định, khung nhìn sẽ bị thay đổi vĩnh viễn.

Mục tiêu bài học trong module `GAME_UNITY`:

1. Phân biệt **theo dõi (follow)**, **look-ahead**, **rung (shake)** và **zoom**; biết tác động đến điều khiển và khả năng quan sát.
2. Thiết kế camera rig tách chuyển động nền khỏi hiệu ứng tạm thời, tương thích Scene, GameObject và Prefab.
3. Viết ví dụ C# dùng `MonoBehaviour`, `LateUpdate`, `SmoothDamp` và nhiễu mượt để rung/zoom không tích lũy vị trí.
4. Phát phản hồi theo sự kiện gameplay như va chạm, tiếp đất, tấn công, đồng thời hạn chế rung và cho người chơi tùy chỉnh.
5. Kiểm thử trên các FPS, tỷ lệ khung hình và thiết bị đích bằng quan sát có tiêu chí cùng Unity Profiler.

Các đoạn mã tập trung vào **camera trực giao cho game 2D** để có thể chạy ngay; phần 3D và Cinemachine được so sánh ở các mục sau.

## 2. Bốn lớp chuyển động có vai trò khác nhau

| Lớp | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Follow** | Camera đặt tâm khung nhìn ở đâu? | Bám nhân vật với độ trễ nhẹ, giới hạn ở biên level. |
| **Look-ahead** | Người chơi nên nhìn thấy phía nào nhiều hơn? | Khi chạy phải, dịch tâm camera thêm một chút sang phải. |
| **Shake/impulse** | Một sự kiện tạo cảm giác mạnh ra sao? | Cú đáp đất, trúng đòn hoặc vụ nổ tạo lệch nhỏ trong thời gian ngắn. |
| **Zoom** | Khung nhìn rộng hay hẹp? | Zoom gần khi tương tác vật phẩm; zoom xa khi nhân vật tăng tốc. |

Nên xem camera có một **tư thế nền** và một **hiệu ứng bổ sung**, thay vì coi mọi thao tác là những lệnh gán `transform.position` độc lập lên cùng GameObject.

```mermaid
flowchart TD
    P[Player Transform và hướng di chuyển] --> F[CameraRig: follow + look-ahead]
    F --> C[Main Camera: local offset]
    E[Sự kiện: đáp đất, sát thương, nổ] --> S[Camera feedback: shake]
    Z[Ngắm bắn, tốc độ chạy, tương tác] --> M[Camera feedback: zoom]
    S --> C
    M --> C
```

Sơ đồ này không bắt buộc dùng hai script trong mọi dự án. Nó diễn đạt **hai quyền sở hữu rõ ràng**: rig sở hữu vị trí theo dõi world space; script hiệu ứng chỉ sở hữu phần lệch local và zoom của camera con.

## 3. Chuẩn bị hierarchy và tọa độ

Trong Scene 2D, tạo hierarchy:

```text
GameplayScene
├── Player                    (Transform; có thể có Rigidbody2D)
└── CameraRig                 (CameraFollowRig2D)
    └── Main Camera           (Camera + CameraFeedback2D)
```

Đặt `CameraRig` ở `(0, 0, 0)`, `Main Camera` con có `localPosition = (0, 0, -10)` và `localRotation = (0, 0, 0)`, chế độ **Orthographic**. Player và hình ảnh level thường ở gần Z=0; camera nhìn dọc trục +Z. Không đặt scale khác `(1,1,1)` trên rig để tránh scale làm méo biên độ rung và tọa độ.

**Nguyên tắc:** `CameraRig.position` là vị trí theo dõi; `MainCamera.localPosition` là offset cơ sở cộng với shake. Mỗi frame hiệu ứng tính lại:

```text
camera.localPosition = baseLocalPosition + shakeOffset
```

Không viết `camera.localPosition += shakeOffset` lặp lại mỗi frame, vì lệch tích lũy. Khi hiệu ứng kết thúc, `shakeOffset = Vector3.zero`; camera trở về offset cơ sở.

## 4. Follow mượt và look-ahead theo hướng nhân vật

Nếu đặt `CameraRig.position = Player.position` tức thời, camera phản hồi sát nhưng có thể làm mọi thay đổi nhỏ của Player hiện thành rung hình. Nếu camera đuổi quá chậm, Player có thể áp sát mép khung hình lúc chạy nhanh. Vì vậy, cần cân bằng tốc độ phản hồi, độ ổn định và vùng quan sát.

### 4.1. `CameraFollowRig2D.cs`

Gắn script dưới đây lên **CameraRig**, không gắn trực tiếp lên camera con:

```csharp
using UnityEngine;

public sealed class CameraFollowRig2D : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField] private Vector2 framingOffset = new Vector2(0f, 1f);
    [SerializeField, Min(0.01f)] private float smoothTime = 0.16f;
    [SerializeField, Min(0f)] private float lookAheadDistance = 1.1f;

    private Vector3 followVelocity;
    private Vector2 lookDirection;

    private void Start()
    {
        SnapToTarget();
    }

    // Hướng từ input hoặc từ hệ thống chuyển động, độ dài tối đa 1.
    public void SetLookDirection(Vector2 direction)
    {
        lookDirection = Vector2.ClampMagnitude(direction, 1f);
    }

    public void SetTarget(Transform newTarget)
    {
        target = newTarget;
        SnapToTarget();
    }

    // Gọi sau khi dịch chuyển tức thời, respawn hoặc đổi target.
    public void SnapToTarget()
    {
        followVelocity = Vector3.zero;
        if (target == null) return;

        transform.position = CalculateDesiredPosition();
    }

    private void LateUpdate()
    {
        if (target == null) return;

        Vector3 desired = CalculateDesiredPosition();
        transform.position = Vector3.SmoothDamp(
            transform.position,
            desired,
            ref followVelocity,
            smoothTime,
            Mathf.Infinity,
            Time.deltaTime);
    }

    private Vector3 CalculateDesiredPosition()
    {
        Vector3 p = target.position;

        return new Vector3(
            p.x + framingOffset.x + lookDirection.x * lookAheadDistance,
            p.y + framingOffset.y + lookDirection.y * lookAheadDistance,
            transform.position.z);
    }
}
```

`LateUpdate` phù hợp để camera theo dõi đối tượng sau khi các script cập nhật chuyển động trong frame. Nếu Player chạy bằng `Rigidbody2D` theo `FixedUpdate`, hãy thử `Rigidbody2D.interpolation` để làm mượt vị trí hiển thị giữa những bước vật lý. Nội suy Rigidbody và làm mượt camera là hai cơ chế riêng; bật cả hai mà không đo có thể khiến camera **trễ quá mức**.

`SetLookDirection` nên nhận hướng đã chuẩn hóa từ motor hoặc bộ điều phối gameplay. Ví dụ khi chạy phải, gọi `SetLookDirection(Vector2.right)`; khi đứng yên gọi `SetLookDirection(Vector2.zero)`. Camera sẽ dần ưu tiên vùng phía trước mà không cần camera script tự đọc Input System, do đó có thể tái sử dụng cho AI, replay hay các thiết bị nhập liệu khác.

**Điểm cần thử:** `smoothTime` nhỏ cho phản hồi nhanh, lớn cho camera êm hơn nhưng có độ trễ. `lookAheadDistance` quá lớn có thể khiến Player lùi sát mép khung nhìn khi đổi hướng đột ngột. Khi respawn/teleport, gọi `SnapToTarget` để tránh camera chạy chậm xuyên cả level.

## 5. Rung camera theo sự kiện, không cộng dồn sai vị trí

Rung camera mô phỏng một xung lực thị giác, thường có ba đặc trưng:

- **Biên độ** `A`: độ lệch tối đa, trong ví dụ tính bằng **world unit** của game 2D.
- **Tần số thay đổi** `f`: tín hiệu nhiễu thay đổi nhanh hay chậm.
- **Thời lượng** `T` và **đường giảm cường độ**: sự kiện mạnh bắt đầu rõ rồi mờ dần.

Một mô hình đơn giản:

```text
offset(t) = A * envelope(t) * noise(t)
envelope(t) = (1 - t / T)^2,  với 0 <= t <= T
```

`noise(t)` có giá trị gần khoảng [-1,1] và thay đổi liên tục theo thời gian. Sử dụng `Mathf.PerlinNoise` giúp chuyển động đỡ giật hơn việc mỗi frame bốc một tọa độ ngẫu nhiên độc lập. Bình phương envelope cho độ mạnh giảm dần về 0.

### 5.1. `CameraFeedback2D.cs`: shake và zoom cùng một nơi

Gắn script lên **Main Camera con của CameraRig**, không gắn lên Player:

```csharp
using UnityEngine;

[RequireComponent(typeof(Camera))]
public sealed class CameraFeedback2D : MonoBehaviour
{
    [Header("Shake")]
    [SerializeField, Min(0f)] private float maxShakeAmplitude = 0.35f;
    [SerializeField, Min(0.1f)] private float noiseFrequency = 18f;

    [Header("Orthographic Zoom")]
    [SerializeField, Min(0.01f)] private float minSize = 3f;
    [SerializeField, Min(0.01f)] private float maxSize = 9f;
    [SerializeField, Min(0.01f)] private float zoomSmoothTime = 0.22f;

    private Camera viewCamera;
    private Vector3 baseLocalPosition;
    private float initialSize;
    private float targetSize;
    private float zoomVelocity;

    private float shakeAmplitude;
    private float shakeDuration;
    private float shakeRemaining;
    private float noisePhase;

    private void Awake()
    {
        viewCamera = GetComponent<Camera>();
        baseLocalPosition = transform.localPosition;
        initialSize = viewCamera.orthographicSize;
        targetSize = initialSize;

        if (!viewCamera.orthographic)
        {
            Debug.LogWarning(
                "CameraFeedback2D chỉ minh họa cho camera Orthographic.",
                this);
            enabled = false;
        }
    }

    // Chính sách đơn giản: sự kiện mới thay thế rung đang chạy.
    public void PlayShake(float amplitude, float duration)
    {
        if (!isActiveAndEnabled || duration <= 0f) return;

        shakeAmplitude = Mathf.Clamp(
            amplitude, 0f, maxShakeAmplitude);
        shakeDuration = duration;
        shakeRemaining = duration;
    }

    // Size nhỏ => zoom gần; size lớn => nhìn rộng hơn.
    public void SetZoomSize(float orthographicSize)
    {
        if (!isActiveAndEnabled) return;

        float min = Mathf.Min(minSize, maxSize);
        float max = Mathf.Max(minSize, maxSize);
        targetSize = Mathf.Clamp(orthographicSize, min, max);
    }

    public void ResetZoom()
    {
        SetZoomSize(initialSize);
    }

    private void LateUpdate()
    {
        float dt = Time.deltaTime;

        viewCamera.orthographicSize = Mathf.SmoothDamp(
            viewCamera.orthographicSize, targetSize,
            ref zoomVelocity, zoomSmoothTime,
            Mathf.Infinity, dt);

        Vector3 shakeOffset = Vector3.zero;
        if (shakeRemaining > 0f && shakeDuration > 0f)
        {
            shakeRemaining = Mathf.Max(0f, shakeRemaining - dt);
            noisePhase += dt * noiseFrequency;

            float fade = shakeRemaining / shakeDuration;
            float strength = shakeAmplitude * fade * fade;

            float nx = Mathf.PerlinNoise(0.37f, noisePhase) * 2f - 1f;
            float ny = Mathf.PerlinNoise(7.83f, noisePhase) * 2f - 1f;
            shakeOffset = new Vector3(nx, ny, 0f) * strength;
        }

        // Không tích lũy offset qua các frame.
        transform.localPosition = baseLocalPosition + shakeOffset;
    }

    private void OnDisable()
    {
        shakeRemaining = 0f;
        shakeAmplitude = 0f;
        zoomVelocity = 0f;
        targetSize = initialSize;
        transform.localPosition = baseLocalPosition;
        if (viewCamera != null)
            viewCamera.orthographicSize = initialSize;
    }
}
```

**Phạm vi của mẫu:** mỗi `PlayShake` mới **thay thế** rung trước, thay vì cộng vô hạn biên độ từ nhiều vụ nổ. Để kết hợp nhiều hiệu ứng cùng lúc, có thể dùng một bộ tổng hợp xung với giới hạn tổng biên độ và chính sách ưu tiên; tránh để nhiều script cùng ghi `localPosition` của Camera.

Giá trị thử ban đầu: `PlayShake(0.12f, 0.20f)` cho tiếp đất nhỏ; `PlayShake(0.28f, 0.30f)` cho nổ gần. Đây là **tham số đề xuất cho prototype**, không phải chuẩn cảm giác cho mọi độ phân giải, thể loại và đối tượng người chơi.

Trong ví dụ, rung và zoom dùng `Time.deltaTime` nên dừng theo scaled time khi `Time.timeScale = 0`. Với menu Pause hoặc phản hồi UI vẫn cần chạy khi game dừng, có thể chủ động dùng `Time.unscaledDeltaTime` cho hiệu ứng thích hợp; nên giữ đồng nhất cách đo thời gian giữa các trạng thái.

### 5.2. Gọi camera feedback bằng sự kiện gameplay

Tạo script thử trên một GameObject riêng, kéo tham chiếu tới `CameraFeedback2D`:

```csharp
using UnityEngine;

public sealed class CameraFeedbackDemo : MonoBehaviour
{
    [SerializeField] private CameraFeedback2D feedback;

    [ContextMenu("Demo/Light Impact")]
    private void LightImpact()
    {
        if (feedback != null) feedback.PlayShake(0.12f, 0.2f);
    }

    [ContextMenu("Demo/Heavy Impact")]
    private void HeavyImpact()
    {
        if (feedback != null) feedback.PlayShake(0.28f, 0.3f);
    }

    [ContextMenu("Demo/Aim Zoom")]
    private void AimZoom()
    {
        if (feedback != null) feedback.SetZoomSize(4f);
    }

    [ContextMenu("Demo/Return Zoom")]
    private void ReturnZoom()
    {
        if (feedback != null) feedback.ResetZoom();
    }
}
```

Khi nhấn Play, chọn Component trong Inspector và chạy các mục `Demo/...` từ menu ngữ cảnh để xem rung/zoom. Không cần mã tạo đạn hay Player phức tạp để thử camera độc lập. Sau khi thử, mới nối vào các sự kiện thực như `OnCollisionEnter2D`, nhận sát thương, hoàn tất nhiệm vụ hoặc vào vùng ngắm bắn.

Với hệ thống lớn, nên để gameplay phát **sự kiện có dữ liệu** (loại, cường độ, vị trí world) rồi một camera director quy đổi thành rung/zoom. Cách này giảm phụ thuộc trực tiếp giữa từng kẻ địch, prefab hiệu ứng và camera cụ thể, đặc biệt khi chuyển Scene.

## 6. Gắn cường độ rung với va chạm và khoảng cách

Không phải va chạm nào cũng cần rung mạnh. Nếu một viên đạn nhỏ và một vụ nổ lớn đều rung 0,3 unit, người chơi mất tín hiệu phân biệt mức độ tác động. Nên xây quy tắc dựa vào **cường độ sự kiện** và khoảng cách tới vùng camera:

```text
normalizedImpact = Clamp01((impact - low) / (high - low))
distanceWeight  = Clamp01(1 - distance / maxDistance)
finalAmplitude  = maxAmplitude * normalizedImpact * distanceWeight
```

Ví dụ với `maxAmplitude=0.3`, `normalizedImpact=0.8` và `distanceWeight=0.5`, kết quả `finalAmplitude=0.12` world unit. Các giá trị `low`, `high` và `maxDistance` phải do thiết kế gameplay chọn, không mặc định mức `Rigidbody2D.relativeVelocity` của mọi tiếp xúc tương đương “sát thương”.

### Một bộ phát sự kiện tiếp đất đơn giản

Nếu va chạm mặt đất xảy ra trên Player có `Rigidbody2D` và `Collider2D`, có thể bắt `OnCollisionEnter2D`, kiểm tra normal hướng lên rồi dựa vào vận tốc tương đối:

```csharp
using UnityEngine;

public sealed class LandingCameraImpulse : MonoBehaviour
{
    [SerializeField] private CameraFeedback2D feedback;
    [SerializeField] private float minImpactSpeed = 4f;
    [SerializeField] private float maxImpactSpeed = 12f;

    private void OnCollisionEnter2D(Collision2D collision)
    {
        if (feedback == null || collision.contactCount == 0) return;

        bool landed = false;
        for (int i = 0; i < collision.contactCount; i++)
        {
            if (collision.GetContact(i).normal.y > 0.6f)
            {
                landed = true;
                break;
            }
        }

        if (!landed) return;

        float impactSpeed = collision.relativeVelocity.magnitude;
        if (impactSpeed < minImpactSpeed) return;

        float amount = Mathf.InverseLerp(
            minImpactSpeed, maxImpactSpeed, impactSpeed);
        feedback.PlayShake(Mathf.Lerp(0.04f, 0.18f, amount), 0.18f);
    }
}
```

Kiểm tra normal giúp giảm rung khi chỉ cọ vào tường. Đây vẫn là **xấp xỉ**: tiếp xúc ở bề mặt dốc, platform chuyển động và nhiều collider có thể cần quy tắc nhận diện mặt đất riêng. Đừng phát rung mỗi lần `OnCollisionStay2D` nếu không muốn camera rung liên tục khi đứng yên; `OnCollisionEnter2D` thích hợp hơn cho một cú đáp đất.

## 7. Zoom: thay đổi khung nhìn nhưng giữ hướng quan sát

### 7.1. Camera Orthographic

Trong camera trực giao, `Camera.orthographicSize` là **nửa chiều cao khung nhìn world space**. Với kích thước `size = 5`, camera nhìn thấy khoảng `10 unit` theo chiều dọc. Nếu giảm size xuống `4`, chiều cao còn `8 unit`, vật thể trông lớn hơn với tỷ lệ khoảng `5/4 = 1,25`.

```text
visibleHeight = 2 * orthographicSize
visibleWidth  = visibleHeight * camera.aspect
```

| Tình huống | Giá trị size ví dụ | Tác dụng |
| --- | ---: | --- |
| Gameplay mặc định | 5 | Khung nhìn cân bằng. |
| Ngắm bắn/kiểm tra vật phẩm | 4 | Thu khung nhìn, tăng tập trung. |
| Chạy nhanh/né đòn nhiều kẻ địch | 6 | Mở rộng vùng quan sát. |
| Trở lại bình thường | 5 | Không để camera kẹt trong zoom tạm thời. |

Không chỉ thay đổi size tức thời nếu điều đó làm người chơi mất định hướng; `Mathf.SmoothDamp` chuyển về mục tiêu mềm hơn. Tuy nhiên, zoom quá chậm có thể khiến thao tác ngắm bắn cảm thấy trễ, vì vậy hãy đặt thời lượng theo mục đích: phản hồi tức thì, thay đổi chiến thuật hay chuyển cảnh.

### 7.2. Camera Perspective trong game 3D

Với camera phối cảnh, `Camera.fieldOfView` điều chỉnh góc nhìn dọc (độ), không phải size world unit. **Giảm FOV** làm khung hình hẹp, vật trông lớn hơn và thay đổi cảm nhận phối cảnh; **di chuyển camera gần mục tiêu (dolly)** cũng làm đối tượng trông lớn, nhưng hiệu ứng phối cảnh và nguy cơ xuyên hình học khác nhau.

Nếu xây game 3D điều khiển nhân vật, không thay `orthographicSize` để mong zoom tác dụng trên camera Perspective. Hãy chọn một owner cho FOV hoặc khoảng cách camera, nội suy chúng có giới hạn, rồi kiểm tra va chạm camera với môi trường bằng kỹ thuật thích hợp (ví dụ raycast/sphere cast từ mục tiêu về vị trí camera mong muốn).

## 8. Biên level, bố cục UI và vấn đề do zoom tạo ra

Một camera follow hoàn chỉnh thường phải giới hạn không nhìn ra ngoài bản đồ. Nhưng khi zoom từ size 5 xuống 4, **kích thước vùng nhìn cũng đổi**, khiến giới hạn tâm camera phải thay đổi theo.

Nếu bounds world của level là `[minX,maxX]`, `[minY,maxY]` và camera orthographic:

```text
halfHeight = camera.orthographicSize
halfWidth  = halfHeight * camera.aspect

cameraX = Clamp(desiredX, minX + halfWidth, maxX - halfWidth)
cameraY = Clamp(desiredY, minY + halfHeight, maxY - halfHeight)
```

Chỉ dùng công thức Clamp nếu level rộng/cao ít nhất bằng vùng nhìn. Nếu nhỏ hơn, nên **đặt tâm ở giữa bounds** cho trục đó thay vì Clamp với khoảng min/max đảo ngược. Khi có rung, camera còn lệch tạm thời khỏi tâm đã clamp; có thể chừa padding trong giới hạn, giảm biên độ gần mép hoặc cho phép một khoảng tràn nhỏ có chủ đích.

HUD nên được thiết kế độc lập với rung gameplay nếu đó là nhu cầu đọc thông tin liên tục. Canvas **Screen Space - Overlay** thường không chịu rung của world camera; UI World Space hoặc Screen Space - Camera có thể chịu ảnh hưởng tùy cấu hình. Tránh đặt các nút Pause/Health HUD làm con của Camera đang rung chỉ vì tiện hierarchy.

Với nhiều tỷ lệ màn hình (16:9, 19.5:9, 4:3), cùng size cho **chiều cao** như nhau nhưng thay đổi vùng nhìn ngang. Look-ahead và mức zoom phải được kiểm tra trên màn hình hẹp, không chỉ trong Game View mặc định.

## 9. Khi dùng Cinemachine thay vì tự điều khiển Camera Transform

Cinemachine cung cấp các công cụ để theo mục tiêu, bố cục, giới hạn vị trí, điều khiển lens, nhiễu và impulse. Với hệ camera nhiều trạng thái, có thể chọn Cinemachine để giảm mã tùy biến; các tên Component/cách cấu hình có khác nhau theo phiên bản (ví dụ Cinemachine 2 dùng Virtual Camera, Cinemachine 3 dùng Cinemachine Camera).

| Nhu cầu | Camera script tự viết trong bài | Hướng tiếp cận với Cinemachine |
| --- | --- | --- |
| Follow và look-ahead | `CameraFollowRig2D` trên root | Dùng cơ chế follow/position damping và composition của camera ảo. |
| Rung lúc va chạm | `CameraFeedback2D.PlayShake` | Dùng noise/Impulse Source + Listener hoặc cơ chế tương ứng của phiên bản. |
| Zoom khi ngắm | `SetZoomSize` và SmoothDamp | Chỉnh lens size/FOV trên camera ảo hoặc blend giữa trạng thái camera. |
| Chuyển mục tiêu/Scene | `SetTarget` và `SnapToTarget` | Thay mục tiêu follow và điều phối transition/blend. |
| Biên level | Tự clamp theo kích thước camera | Dùng confiner phù hợp (2D/3D) và kiểm tra đường biên thực. |

**Quy tắc không xung đột:** nếu Cinemachine đang sở hữu transform/lens của Camera thực thông qua Brain, đừng chạy thêm script tự ghi `MainCamera.transform` hoặc `orthographicSize` mỗi `LateUpdate` mà không thiết kế thứ tự rõ ràng. Một người sở hữu vị trí/lens; hiệu ứng bổ sung đi qua pipeline của hệ đó.

Không nhất thiết cài Cinemachine chỉ để có một cú rung đơn giản, nhưng khi cần nhiều mục tiêu, camera blend, khu vực giới hạn và nhiều state, công cụ này có thể giúp bảo trì dễ hơn. Chọn theo độ phức tạp và phiên bản Unity/package của project.

## 10. Hiệu ứng phải có giới hạn và lựa chọn tiếp cận

Rung và zoom ảnh hưởng trực tiếp tới khả năng quan sát và cảm giác chóng mặt. Nên có chính sách:

| Điều kiện | Quy tắc đề xuất |
| --- | --- |
| Va chạm nhỏ lặp nhanh | Giảm biên độ, đặt thời lượng ngắn; không cộng vô hạn các xung. |
| Nổ lớn gần Player | Rung mạnh hơn nhưng giới hạn, cân theo khoảng cách và mức quan trọng. |
| Đang ngắm mục tiêu nhỏ | Hạn chế rung để không phá thao tác chính xác. |
| Pause/menu hoặc cutscene nhạy cảm | Tắt hoặc dùng unscaled time theo thiết kế; không đưa UI thông tin vào cùng rung. |
| Người chơi dễ khó chịu bởi chuyển động | Có **Screen Shake Intensity** từ 0 đến 100% hoặc công tắc tắt; cân nhắc giảm zoom chuyển động. |
| Thiết bị yếu | Tránh tạo coroutine/alloc dữ liệu cho từng xung nếu không cần; đo frame time thật. |

Cường độ rung nên được nhân với `userShakeScale` nằm từ 0 đến 1 trước khi áp dụng; nếu bằng 0, kết quả bằng offset không nhưng gameplay va chạm vẫn hoạt động. Không gắn hệ thống sát thương với điều kiện “rung đã chạy” vì người chơi có thể tắt hiệu ứng.

Một trường `Screen Shake Intensity` trong phần cài đặt cũng giúp nhóm thiết kế so sánh cảm giác: tắt rung để đánh giá camera follow, bật rung mức thấp để kiểm thử phản hồi, tăng dần đến mức vẫn giữ độ dễ đọc của cảnh.

## 11. Kiểm thử cảm giác và đo hiệu năng

Trong một Scene thử nghiệm, đặt Player chuyển động qua ba khu vực: hành lang hẹp, khu vực mở và mép bản đồ. Có một điểm đáp đất, một vật nổ thử và UI nút “Aim”. Gắn CameraRig theo hierarchy ở phần 3, rồi thử lần lượt **từng hiệu ứng** trước khi bật đồng thời.

| Ca thử | Thao tác | Kết quả cần thấy |
| --- | --- | --- |
| Theo mục tiêu | Player đi phải/trái rồi dừng | Camera theo mượt, không trôi vô hạn và không giật khi đổi hướng. |
| Look-ahead | Đặt hướng X=+1, rồi X=-1 | Camera cho thấy phía trước hợp lý, không đẩy Player khỏi vùng nhìn quá xa. |
| Teleport/respawn | Chuyển Player sang vị trí xa, gọi `SnapToTarget` | Camera tới ngay đích, không chạy xuyên level trong nhiều giây. |
| Rung nhỏ | `PlayShake(0.12, 0.2)` | Rung ngắn, mờ dần và về đúng local offset ban đầu. |
| Rung liên tiếp | Gọi hai rung khi rung thứ nhất chưa hết | Áp dụng chính sách “xung mới thay thế”, không tích lũy vị trí hay vượt giới hạn. |
| Zoom gần | Đổi size từ 5 sang 4 | Vùng nhìn từ 10 xuống 8 unit theo chiều dọc; chuyển động mượt. |
| Reset zoom | `ResetZoom()` | Trở về size gốc, không còn hiệu ứng sau khi tắt/bật script. |
| Gần mép level | Chạy sát biên rồi rung/zoom | Không lộ phần ngoài level quá mức cho phép của thiết kế. |
| HUD và Pause | Mở Pause, bật/tắt camera feedback | UI vẫn dễ đọc, không bị rung không chủ đích. |
| FPS khác nhau | Chạy ở 30/60/120 FPS thực tế | Thời lượng rung/zoom gần giống nhau; không lệ thuộc số frame. |
| Thiết bị khác | Kiểm tra điện thoại/tay cầm và màn hình rộng/hẹp | Không gây mất mục tiêu, khó chịu quá mức hoặc tụt FPS đáng kể. |

### Phân biệt lỗi và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
| --- | --- | --- |
| Camera đi xa dần sau nhiều cú rung | Dùng `+=` cho vị trí rung qua từng frame | Đặt lại `baseLocalPosition + shakeOffset` mỗi frame. |
| Shake rất gắt ở FPS cao | Bốc random vị trí độc lập mỗi frame | Dùng noise theo **thời gian**, có tần số và envelope rõ ràng. |
| Player trông giật dù camera được SmoothDamp | Rigidbody2D cập nhật theo fixed timestep, camera đọc vị trí thô | Thử interpolation và thứ tự cập nhật camera. |
| Camera chậm khi đổi hướng | `smoothTime` lớn, look-ahead quá mạnh hoặc hai lớp damping | Tắt từng lớp, đo thời gian camera bắt kịp. |
| Zoom không có tác dụng | Camera Perspective nhưng script thay `orthographicSize` | Kiểm tra projection mode và API lens tương ứng. |
| Zoom lộ phần ngoài level | Clamp tâm không xét `orthographicSize` mới | Tính lại nửa vùng nhìn theo zoom và aspect. |
| Hiệu ứng không hết khi Pause | Dùng scaled time nên hiệu ứng đứng lại ở thời điểm Pause | Quyết định dùng scaled/unscaled time theo thiết kế. |
| Cinemachine làm mất rung tự viết | Hai hệ thống cùng điều khiển Camera/lens | Chỉ định một owner, đưa feedback vào pipeline tương ứng. |
| FPS giảm khi nhiều vụ nổ | Nhiều script/coroutine/alloc hoặc hiệu ứng render đi kèm | Profiler CPU/GC/GPU trên build thiết bị đích. |

Camera feedback thuần toán học thường không phải tác vụ nặng, nhưng hiệu ứng đi kèm như particle, blur, post-processing, âm thanh và thay đổi render target có thể làm tăng CPU/GPU/bộ nhớ. Dùng Unity Profiler (CPU, GPU, GC), kiểm tra frame time và thiết bị đích, không đánh giá hiệu năng chỉ từ Scene View.

## 12. Bài tập vận dụng: nhân vật chạy, ngắm và tiếp đất

Một game 2D có camera Orthographic mặc định `size=5`, CameraRig theo Player và ba phản hồi:

- Khi nhân vật chạy, look-ahead theo hướng di chuyển, tối đa `1.2 unit`.
- Khi ngắm, camera zoom tới `size=4` trong khi vẫn bảo đảm thấy mục tiêu.
- Khi tiếp đất nhẹ, rung `0.10 unit` trong `0.18 giây`; khi nổ gần, rung `0.30 unit` trong `0.30 giây`.

**Yêu cầu:**

1. Đề xuất hierarchy GameObject và chỉ rõ script nào ghi world position, script nào ghi local offset/lens.
2. Tính chiều cao khung nhìn world ở size 5 và size 4; tỷ lệ phóng đại tương đối.
3. Nêu cách giảm rung của vụ nổ theo khoảng cách và giới hạn tổng biên độ.
4. Nếu Player bị teleport khi camera đang shake, hãy nêu thao tác nào cần gọi để camera không trôi hoặc kéo dài đoạn di chuyển.
5. Thiết kế ít nhất sáu ca thử có FPS 30/60, biên level, màn hình hẹp, Pause, hai cú nổ liên tiếp và tùy chọn tắt rung.

### Tự đối chiếu

- CameraRig follow/look-ahead world space; camera con nhận rung bằng local offset và điều khiển `orthographicSize`. Không có hai script cùng cộng vị trí rung vào Camera.
- Ở `size=5`, cao `10 unit`; ở `size=4`, cao `8 unit`; vật thể có kích thước hiển thị lớn hơn khoảng **25%** nếu các yếu tố khác không đổi.
- Ví dụ dùng `A = Amax * Clamp01(1 - distance / maxDistance)` rồi nhân cường độ người chơi. Giới hạn độ lớn offset; không cộng liên tiếp không kiểm soát.
- Khi teleport, gọi `CameraFollowRig2D.SnapToTarget()` để xóa vận tốc làm mượt cũ; hiệu ứng rung vẫn chỉ là local offset và tự về 0 sau thời lượng của nó.
- Khi tắt shake, gameplay vẫn nhận sát thương/tiếp đất; chỉ biên độ phản hồi bằng 0. Camera không được zoom/rung làm khuất HUD hoặc lộ phần ngoài level trái chủ đích.

## 13. Ghi nhớ

**Camera follow** tạo bố cục ổn định, **look-ahead** cho biết vùng sắp di chuyển, **shake** làm rõ cường độ sự kiện và **zoom** thay đổi lượng thông tin được nhìn thấy. Hãy tách tư thế nền khỏi hiệu ứng tạm thời, tính rung theo thời gian có suy giảm, nội suy zoom có giới hạn và trả mọi hiệu ứng về trạng thái cơ sở.

Khi đưa vào game Unity thực tế, kiểm tra thêm Rigidbody/interpolation, vòng đời Scene/Prefab, hệ camera có sẵn như Cinemachine, UI, tỷ lệ màn hình và khả năng giảm hiệu ứng vì sự thoải mái của người chơi. Một phản hồi camera tốt **làm gameplay dễ hiểu hơn**, không đánh đổi khả năng quan sát, độ chính xác điều khiển hay hiệu năng trên thiết bị đích.
