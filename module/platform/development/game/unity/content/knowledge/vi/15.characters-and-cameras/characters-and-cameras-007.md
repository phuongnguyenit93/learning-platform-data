# Xử lý vật cản, clipping và bố cục khung hình trong Unity

## 1. Bối cảnh và mục tiêu

Trong trò chơi 3D Unity, một camera bám theo nhân vật thường hoạt động tốt ở không gian mở nhưng dễ gặp sự cố trong hành lang hẹp: tường chắn ngang giữa nhân vật và camera, camera xuyên vào trụ đá, mặt nhân vật bị cắt sát màn hình, hoặc nhân vật biến khỏi vùng nhìn khi chuyển sang màn hình dọc. Trong game 2D, vấn đề tương tự xuất hiện khi camera đi ra ngoài biên level, sprite vượt mép màn hình hay HUD bị che bởi vùng khuyết của thiết bị.

Chương **Nhân vật và camera** của module **GAME_UNITY** xem camera như một hệ thống kết nối gameplay, scene, prefab, vật lý, hình ảnh và trải nghiệm trên thiết bị đích. Bài này tập trung vào ba trách nhiệm:

- **Vật cản (obstruction/occlusion):** điều gì xảy ra khi môi trường nằm giữa camera và chủ thể?
- **Clipping:** điều gì xảy ra khi hình học nằm ngoài vùng hiển thị hoặc bị cắt bởi mặt phẳng near/far?
- **Bố cục khung hình (framing/composition):** giữ nhân vật, mục tiêu, khoảng nhìn và HUD ở vị trí dễ quan sát trên nhiều tỉ lệ màn hình như thế nào?

Sau bài học, bạn có thể chẩn đoán đúng nguyên nhân, dùng raycast hoặc shape cast để điều chỉnh vị trí camera, cấu hình clipping plane hợp lý, đọc tọa độ viewport, áp dụng vùng an toàn màn hình và tạo các ca thử nghiệm ở tốc độ khung hình khác nhau.

## 2. Không được gộp mọi lỗi thành “camera clipping”

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra đầu tiên |
| --- | --- | --- |
| Tường che kín nhân vật nhưng camera không xuyên tường | **Occlusion:** có vật cản trên đường nhìn | Raycast/SphereCast từ điểm nhìn đến camera; chọn chính sách dịch camera hoặc làm mờ vật cản |
| Camera đi xuyên bức tường khi bám nhân vật | Camera thay đổi Transform mà không có kiểm tra vật cản | Cast theo đường đi hoặc từ pivot tới vị trí mong muốn; lọc layer |
| Khi camera quá sát, đầu nhân vật bị cắt ngang | **Near clipping plane** cắt hình học gần camera | `Camera.nearClipPlane`, khoảng cách camera–chủ thể, kích thước near plane |
| Vật thể ở rất xa đột nhiên biến mất | **Far clipping plane**, culling hoặc LOD | `farClipPlane`, frustum, layer/culling mask và LOD Group |
| Hai mặt phẳng chồng nhau nhấp nháy | **Z-fighting**, vấn đề độ chính xác depth buffer | Khoảng cách giữa hai mặt, near/far range và shader/depth |
| Nhân vật quá nhỏ trên màn hình siêu rộng | FOV/orthographic size và quy tắc framing | Tỉ lệ khung hình, framing mục tiêu, giới hạn zoom |
| Nút Pause bị notch/bo góc màn hình che | UI chưa áp dụng **safe area** | Canvas, `Screen.safeArea`, anchor của UI |
| Camera rung dù Rigidbody chuyển động ổn | Lệch lịch cập nhật hoặc thiếu interpolation | `Update`/`FixedUpdate`/`LateUpdate` và Rigidbody interpolation |

Một **camera không phải Rigidbody** mặc định: việc thay `camera.transform.position` không tự gọi hệ thống collision để tránh tường. Bên cạnh đó, truy vấn vật lý phát hiện **Collider**, còn camera dựng hình dựa trên **Renderer**. Một vật có thể nhìn thấy nhưng không có Collider; ngược lại, một Collider có thể tồn tại mà không có MeshRenderer.

## 3. Điểm nhìn, vị trí mong muốn và vùng an toàn

Một camera góc nhìn thứ ba thường có:

1. **Target:** Transform của nhân vật hoặc một anchor được thiết kế riêng trên prefab.
2. **Pivot / điểm ngắm:** ví dụ vị trí đầu/ngực nhân vật, dùng để xác định đường nhìn.
3. **Desired camera position:** vị trí camera lý tưởng khi không có vật cản.
4. **Resolved camera position:** vị trí cuối sau xử lý tường và giới hạn level.

```text
      Camera mong muốn ●
                      \
                 [Tường]
                        \
                         ● Điểm ngắm (pivot)
                         │
                       Nhân vật

  Khi tường chắn, camera phải tiến gần pivot hoặc dùng cách
  làm mờ/ẩn vật cản; không giữ nguyên vị trí xuyên hình học.
```

Điểm ngắm **không nên mặc định là pivot của model ở chân**. Với nhân vật cao 2 đơn vị, điểm nhìn ở gần ngực/đầu giúp người chơi quan sát hướng di chuyển tốt hơn. Tuy nhiên, đặt pivot quá cao có thể khiến các vật cản trên trần tác động tới camera không mong muốn.

### 3.1. Ba chính sách khi có vật cản

| Chính sách | Cách hoạt động | Khi phù hợp / đánh đổi |
| --- | --- | --- |
| **Pull-in** | Đưa camera về gần pivot trước bề mặt cản | Game góc nhìn thứ ba, phòng nhỏ; có thể khiến nhân vật quá lớn trong khung |
| **Fade/occlusion transparency** | Giữ camera, làm mờ Renderer chắn giữa camera và nhân vật | Game chiến thuật/isometric hoặc level nhiều cột; cần quản lý material và khôi phục alpha |
| **Reposition / shoulder swap** | Dịch sang bên, nâng camera hoặc chuyển vai trái/phải | Shooter, hành lang; cần tránh nhảy góc máy và không phá hướng ngắm |

Một game có thể kết hợp các chính sách: bình thường dùng pull-in, khi camera quá gần thì chuyển sang góc nhìn gần hoặc làm mờ phần nhân vật chắn tâm ngắm. **Không có một thuật toán tránh tường đúng cho mọi loại camera.**

## 4. Raycast, SphereCast và Collider: kiểm tra điều gì?

### 4.1. Raycast chỉ có đường tâm

`Physics.Raycast(pivot, direction, out hit, distance, mask, QueryTriggerInteraction.Ignore)` phát hiện Collider trên một **tia không có bề dày**. Nó hữu ích để biết tường có nằm trên đường nhìn từ camera tới nhân vật không; nhưng một tia trúng/miss **không đảm bảo toàn bộ hình chữ nhật near plane** không xuyên vào cạnh tường.

### 4.2. SphereCast quét một thể tích

`Physics.SphereCast` quét một hình cầu từ pivot về vị trí camera mong muốn. Với bán kính đủ lớn, nó có thể giữ khoảng cách an toàn hơn so với ray đơn, nhất là ở góc tường.

```csharp
Vector3 displacement = desiredCameraPosition - pivot;
float length = displacement.magnitude;

if (length > 0.0001f)
{
    Vector3 direction = displacement / length;
    bool blocked = Physics.SphereCast(
        pivot, 0.25f, direction, out RaycastHit hit,
        length, obstacleMask, QueryTriggerInteraction.Ignore);

    float allowed = blocked
        ? Mathf.Max(0f, hit.distance - 0.05f)
        : length;

    Vector3 resolved = pivot + direction * allowed;
}
```

Đây là **đoạn minh họa bên trong một phương thức**; biến `resolved` là vị trí sẽ sử dụng sau bước kiểm tra. Khoảng `hit.distance` của SphereCast là **quãng dịch chuyển của tâm hình cầu** cho đến lúc hình cầu chạm Collider; nó không tương đương khoảng cách tới `hit.point` trên bề mặt.

**Các giới hạn phải hiểu trước khi sử dụng:**

- `SphereCast` **không bảo đảm báo Collider đã chồng lấn với hình cầu ngay tại vị trí bắt đầu**. Nếu pivot nằm trong tường, cần xử lý overlap/điểm spawn riêng.
- Chỉ xét các **Collider** có layer trong mask và được phép theo `QueryTriggerInteraction`. Mesh không có Collider sẽ không chắn query dù vẫn che hình ảnh.
- Bán kính cast quá nhỏ có thể để góc near plane chui vào tường; quá lớn khiến camera bị đẩy vào gần nhân vật sớm hơn cần thiết.
- Đừng đưa collider của chính nhân vật hoặc trigger tương tác vào mask vật cản của camera; pivot thường nằm ngay trong vùng collider của nhân vật.
- Nếu nhiều Collider cùng chắn đường, cast một hit ưu tiên va chạm gần nhất theo truy vấn; khi cần phân loại các bề mặt xuyên qua được, phải chủ động lọc hoặc dùng query nhiều hit.

## 5. Ví dụ C#: camera góc nhìn thứ ba tránh vật cản

Ví dụ sau dùng **Physics 3D** và không phụ thuộc Cinemachine. Nó giữ camera ở một offset theo hướng quay ngang của nhân vật, đưa camera vào **ngay khi phát hiện tường**, nhưng **trả camera ra xa mượt** để tránh hiện tượng bật tới lui sau khi vượt góc.

Tạo file `ObstructionAwareCamera.cs`:

```csharp
using UnityEngine;

namespace MiniRunner.CameraSystem
{
    [RequireComponent(typeof(Camera))]
    public sealed class ObstructionAwareCamera : MonoBehaviour
    {
        [SerializeField] private Transform _target;
        [SerializeField] private Vector3 _localOffset =
            new Vector3(0f, 1.0f, -4.0f);
        [SerializeField, Min(0f)] private float _focusHeight = 1.4f;
        [SerializeField] private LayerMask _obstacleLayers;
        [SerializeField, Min(0.02f)] private float _castRadius = 0.25f;
        [SerializeField, Min(0f)] private float _surfaceGap = 0.05f;
        [SerializeField, Min(0.01f)]
        private float _returnSmoothTime = 0.18f;

        private float _currentDistance;
        private float _distanceVelocity;
        private bool _initialized;
        private bool _wasPivotOverlapping;

        private void OnEnable()
        {
            _initialized = false;
            _distanceVelocity = 0f;
        }

        private void LateUpdate()
        {
            if (_target == null)
            {
                return;
            }

            // Chỉ dùng yaw của nhân vật; không nghiêng camera theo cúi/ngửa.
            Vector3 forward = Vector3.ProjectOnPlane(
                _target.forward, Vector3.up);

            if (forward.sqrMagnitude < 0.000001f)
            {
                forward = Vector3.forward;
            }

            Quaternion yaw = Quaternion.LookRotation(
                forward.normalized, Vector3.up);

            Vector3 pivot =
                _target.position + Vector3.up * _focusHeight;
            Vector3 offsetWorld = yaw * _localOffset;
            float desiredDistance = offsetWorld.magnitude;

            if (desiredDistance <= 0.0001f)
            {
                return;
            }

            Vector3 direction = offsetWorld / desiredDistance;

            if (!_initialized)
            {
                _currentDistance = desiredDistance;
                _initialized = true;
            }

            // Nếu pivot nằm trong vật cản, cast không đủ để giải quyết.
            bool pivotOverlaps = Physics.CheckSphere(
                pivot, _castRadius, _obstacleLayers,
                QueryTriggerInteraction.Ignore);

            if (pivotOverlaps && !_wasPivotOverlapping)
            {
                Debug.LogWarning(
                    "Camera pivot đang overlap môi trường; " +
                    "cần kiểm tra vị trí target/spawn.", this);
            }

            _wasPivotOverlapping = pivotOverlaps;

            float safeDistance = desiredDistance;

            if (Physics.SphereCast(
                pivot, _castRadius, direction,
                out RaycastHit hit, desiredDistance,
                _obstacleLayers, QueryTriggerInteraction.Ignore))
            {
                safeDistance = Mathf.Max(
                    0f, hit.distance - _surfaceGap);
            }

            // Di chuyển vào nhanh để không xuyên tường;
            // hồi ra theo SmoothDamp khi khoảng trống tăng.
            if (safeDistance < _currentDistance)
            {
                _currentDistance = safeDistance;
                _distanceVelocity = 0f;
            }
            else
            {
                _currentDistance = Mathf.SmoothDamp(
                    _currentDistance, safeDistance,
                    ref _distanceVelocity, _returnSmoothTime,
                    Mathf.Infinity, Time.deltaTime);
            }

            _currentDistance = Mathf.Clamp(
                _currentDistance, 0f, desiredDistance);

            transform.position =
                pivot + direction * _currentDistance;

            Vector3 viewDirection = pivot - transform.position;
            transform.rotation = viewDirection.sqrMagnitude > 0.000001f
                ? Quaternion.LookRotation(viewDirection, Vector3.up)
                : yaw;
        }

        public void SnapAfterTeleport()
        {
            _initialized = false;
            _distanceVelocity = 0f;
        }

        private void OnDrawGizmosSelected()
        {
            if (_target == null)
            {
                return;
            }

            Vector3 pivot =
                _target.position + Vector3.up * _focusHeight;

            Gizmos.color = Color.cyan;
            Gizmos.DrawWireSphere(pivot, _castRadius);
            Gizmos.DrawLine(pivot, transform.position);
        }
    }
}
```

### 5.1. Lắp vào scene

1. Tạo `Player` có Transform quay theo hướng di chuyển; các collider gameplay của Player đặt trên layer riêng, ví dụ `Player`.
2. Tạo các khối tường và cột bằng `Cube` có `BoxCollider`, gán layer `CameraObstacle`.
3. Gắn script lên **Camera** có component `Camera`; kéo `Player` vào `_target`, chỉ chọn `CameraObstacle` ở `_obstacleLayers`.
4. Dùng offset mặc định `(0,1,-4)`, focus height `1.4`, cast radius `0.25` và surface gap `0.05` làm điểm bắt đầu, rồi thử trong hành lang hẹp.
5. Di chuyển Player sát tường, quay về góc khuất và quan sát camera tiến gần ngay, sau đó lùi ra mượt. Bật **Gizmos** để xem pivot và đường tới vị trí camera đã giải quyết.

**Phạm vi và giới hạn mẫu:**

- Camera luôn theo hướng yaw của nhân vật, **không phải hệ orbit camera độc lập theo chuột/analog**. Nếu game có orbit, hãy tính desired offset từ góc orbit rồi áp cùng thuật toán va chạm.
- Script minh họa **tránh vật cản bằng cast**, chưa có cơ chế giữ **mọi góc của near clipping plane** ngoài hình học. Với góc rất hẹp, vẫn có thể cần near-plane probe, giảm khoảng cách/fade nhân vật hoặc đổi vai camera.
- Khi camera tiến sát pivot, nhân vật có thể che toàn bộ màn hình. Không ép khoảng cách tối thiểu lớn hơn vị trí collision hợp lệ vì điều đó có thể làm camera xuyên lại vào tường.
- `CheckSphere` chỉ cảnh báo trường hợp **pivot** đã nằm trong hình học cản; nó **không tự giải quyết penetration**. Cần sửa spawn, hình học hoặc thiết kế pivot.
- Với nhân vật di chuyển bằng Rigidbody, bật **interpolation** khi phù hợp và kiểm tra camera trong `LateUpdate`; teleport nên gọi `SnapAfterTeleport()` để bỏ trạng thái khoảng cách cũ.

## 6. Clipping plane: không đồng nghĩa va chạm vật lý

Camera perspective có hai mặt phẳng giới hạn độ sâu chính:

- `Camera.nearClipPlane`: hình học gần hơn mặt phẳng này bị cắt khỏi hình ảnh.
- `Camera.farClipPlane`: hình học xa hơn mặt phẳng này không được vẽ theo camera đó.

Ví dụ near = `0.3` và far = `1000` (theo đơn vị world): phần hình học cách camera dưới khoảng near theo trục nhìn có thể bị cắt, cho dù `Physics.Raycast` không hề báo va chạm. Hình học còn phải nằm trong **frustum** về hướng và chiều rộng/góc nhìn; không phải cứ nằm giữa near và far là được nhìn thấy.

### 6.1. Near clipping, camera sát nhân vật và mặt phẳng nhìn

Ở camera perspective, chiều cao của hình chữ nhật tại mặt phẳng near là:

\[
h_{\mathrm{near}}
= 2n\tan\left(\frac{\mathrm{FOV}_{\mathrm{vertical}}}{2}\right),
\qquad w_{\mathrm{near}} = h_{\mathrm{near}}\cdot \mathrm{aspect}
\]

Trong đó `n` là `nearClipPlane` và FOV là góc nhìn **theo chiều dọc**. Ví dụ với `near = 0.3`, `FOV = 60°` và aspect `16/9`:

- Nửa chiều cao near plane xấp xỉ `0.173` đơn vị.
- Nửa chiều rộng gần `0.308` đơn vị.
- Khoảng cách từ tâm near plane tới một góc xấp xỉ `0.353` đơn vị.

Các số này giải thích vì sao raycast **trùng tâm camera** có thể không thấy tường nhưng **góc near plane** vẫn xuyên vào tường.

Đo bằng C# trên Camera perspective:

```csharp
Camera cam = GetComponent<Camera>();
float halfHeight = cam.nearClipPlane *
    Mathf.Tan(cam.fieldOfView * 0.5f * Mathf.Deg2Rad);
float halfWidth = halfHeight * cam.aspect;
float halfDiagonal = Mathf.Sqrt(
    halfHeight * halfHeight + halfWidth * halfWidth);
```

`halfDiagonal` chỉ là kích thước hình học hữu ích để chọn **bán kính probe bảo thủ**; dùng một SphereCast không phải lời bảo đảm tuyệt đối rằng cả near plane luôn trống. Với camera **orthographic**, kích thước khung nhìn do `orthographicSize` và aspect quyết định, không dùng công thức perspective nói trên.

### 6.2. Sửa clipping đúng chỗ

| Trường hợp | Giải pháp phù hợp |
| --- | --- |
| Mặt nhân vật bị cắt khi camera ép sát | Đừng chỉ giảm near về rất nhỏ; cân nhắc vị trí camera, fade/hide mesh gần camera hoặc chuyển phong cách nhìn |
| Mép tường cắt vào góc màn hình | Dùng hình truy vấn phù hợp với near plane, thêm khoảng đệm, kiểm tra góc nhìn và tỉ lệ màn hình |
| Cảnh xa mất sớm | Xem lại `farClipPlane`, camera culling mask, LOD, fog và mục tiêu hiển thị |
| Bề mặt chồng nhau nhấp nháy | Tách hình học đồng phẳng, sửa depth bias/shader nếu cần; tránh near cực nhỏ và far quá lớn không cần thiết |
| Camera đi ra ngoài biên level | Ràng buộc vị trí camera theo thể tích level hoặc dùng công cụ confiner phù hợp |

Near quá nhỏ cùng far quá lớn có thể làm **độ chính xác depth buffer** kém ở một số cấu hình, góp phần gây z-fighting. Chọn tỉ lệ near/far phù hợp với kích thước thế giới và nền tảng; đừng dùng far = vô hạn chỉ vì không muốn thấy clipping.

**Occlusion culling khác camera obstruction:** Occlusion culling quyết định Renderer nào không cần vẽ vì bị che, nhằm tối ưu hiển thị. Nó **không tự kéo camera ra khỏi tường** và cũng không thể thay SphereCast/camera collision.

## 7. Bố cục khung hình: vị trí nhân vật trên màn hình

Camera cần giữ chủ thể **dễ nhìn**, chứ không chỉ giữ nó nằm trong frustum.

- **Headroom:** chừa khoảng trống hợp lý phía trên đầu, nhất là khi nhân vật nhảy hoặc ngắm cao.
- **Look-ahead / lead room:** chừa thêm không gian **trước hướng di chuyển** để người chơi phản ứng với vật cản.
- **Dead zone / soft zone:** cho phép mục tiêu di chuyển một khoảng nhỏ mà camera chưa bám ngay; giảm cảm giác rung khi nhân vật lắc qua lại.
- **Zoom, FOV và khoảng cách:** thay đổi bao nhiêu cảnh được đưa vào màn hình; không xem FOV là phép thay thế hoàn toàn cho di chuyển camera.
- **Nhiều chủ thể:** camera co khung/zoom để hai nhân vật cùng hiện diện, với giới hạn tỉ lệ và vùng an toàn.

### 7.1. World space, viewport và screen space

`Camera.WorldToViewportPoint(worldPoint)` đổi một tọa độ world sang viewport của camera. Viewport sử dụng:

- `x = 0` ở mép trái, `x = 1` ở mép phải.
- `y = 0` ở mép dưới, `y = 1` ở mép trên.
- `z` là độ sâu dọc hướng nhìn của camera theo đơn vị world; **`z > 0`** cho điểm ở phía trước camera.

Điểm có `x` hoặc `y` ngoài khoảng `[0,1]` có thể nằm ngoài khung, và **`z > 0` không tự bảo đảm điểm không bị tường che**. Kiểm tra bố cục và kiểm tra occlusion là hai bước khác nhau.

Tạo file `TargetFrameProbe.cs`:

```csharp
using UnityEngine;

namespace MiniRunner.CameraSystem
{
    public sealed class TargetFrameProbe : MonoBehaviour
    {
        [SerializeField] private Camera _camera;
        [SerializeField] private Transform _subject;
        [SerializeField, Range(0f, 0.45f)]
        private float _viewportMargin = 0.1f;

        private bool _hadState;
        private bool _wasInSafeFrame;

        private void LateUpdate()
        {
            if (_camera == null || _subject == null)
            {
                return;
            }

            Vector3 viewport =
                _camera.WorldToViewportPoint(_subject.position);

            bool inSafeFrame =
                viewport.z > 0f &&
                viewport.x >= _viewportMargin &&
                viewport.x <= 1f - _viewportMargin &&
                viewport.y >= _viewportMargin &&
                viewport.y <= 1f - _viewportMargin;

            if (!_hadState || inSafeFrame != _wasInSafeFrame)
            {
                Debug.Log(
                    "Subject inside safe frame: " + inSafeFrame +
                    " | viewport=" + viewport, this);
            }

            _hadState = true;
            _wasInSafeFrame = inSafeFrame;
        }
    }
}
```

Script này kiểm tra **đúng một điểm `_subject.position`**, không phải toàn bộ kích thước nhân vật. Với boss cao hoặc hai người chơi, phải xét điểm đại diện, các góc bounds hoặc vùng chiếm màn hình của các Renderer phù hợp. Nếu camera và probe nằm ở hai script đều dùng `LateUpdate`, Unity không mặc định bảo đảm thứ tự chạy giữa chúng: để đo vị trí cuối cùng của frame, cấu hình script execution order hoặc tổ chức lời gọi probe **sau khi** camera đã cập nhật. Để đánh giá thực tế, dùng Game view ở nhiều aspect và quan sát cả khi nhân vật nhảy/cúi/tấn công.

### 7.2. Perspective và Orthographic

| Kiểu camera | Điều chỉnh framing thường gặp | Lưu ý |
| --- | --- | --- |
| **Perspective** | `fieldOfView`, khoảng cách, offset, hướng nhìn | Chủ thể gần trông lớn hơn; thay đổi FOV ảnh hưởng phối cảnh |
| **Orthographic** | `orthographicSize`, offset, bounds camera | Kích thước theo độ sâu không đổi; `orthographicSize` là **nửa chiều cao vùng nhìn world** |

Với orthographic camera, chiều cao nhìn thấy trong world xấp xỉ `2 × orthographicSize`, chiều rộng là `2 × orthographicSize × aspect`. Vì thế, khi giữ nguyên `orthographicSize` nhưng chuyển từ màn hình rộng sang dọc, **chiều rộng thế giới nhìn thấy giảm mạnh**; camera 2D có thể cần điều chỉnh framing hoặc giới hạn hành lang.

## 8. Safe area: bố cục UI khác bố cục gameplay

Trên điện thoại có notch, góc bo hoặc vùng cử chỉ hệ thống, các nút bấm sát mép có thể bị che. Unity có `Screen.safeArea`, trả về hình chữ nhật **tọa độ pixel màn hình** được xem là an toàn cho UI.

Tạo GameObject `SafeAreaRoot` là một `RectTransform` con của Canvas toàn màn hình. Gắn file `SafeAreaFitter.cs` lên một GameObject UI và gán `SafeAreaRoot`:

```csharp
using UnityEngine;

namespace MiniRunner.CameraSystem
{
    public sealed class SafeAreaFitter : MonoBehaviour
    {
        [SerializeField] private RectTransform _safeAreaRoot;

        private Rect _lastSafeArea;
        private int _lastWidth = -1;
        private int _lastHeight = -1;

        private void Start()
        {
            ApplySafeArea();
        }

        private void Update()
        {
            if (!_lastSafeArea.Equals(Screen.safeArea) ||
                _lastWidth != Screen.width ||
                _lastHeight != Screen.height)
            {
                ApplySafeArea();
            }
        }

        private void ApplySafeArea()
        {
            if (_safeAreaRoot == null ||
                Screen.width <= 0 || Screen.height <= 0)
            {
                return;
            }

            Rect area = Screen.safeArea;

            _safeAreaRoot.anchorMin = new Vector2(
                area.xMin / Screen.width,
                area.yMin / Screen.height);

            _safeAreaRoot.anchorMax = new Vector2(
                area.xMax / Screen.width,
                area.yMax / Screen.height);

            _safeAreaRoot.offsetMin = Vector2.zero;
            _safeAreaRoot.offsetMax = Vector2.zero;

            _lastSafeArea = area;
            _lastWidth = Screen.width;
            _lastHeight = Screen.height;
        }
    }
}
```

**Giả định:** Canvas/RectTransform cha phủ toàn bộ màn hình và `SafeAreaRoot` dùng anchor theo đơn vị chuẩn hóa của cha. Nếu UI nằm trong nested Canvas, có viewport riêng hoặc hệ scale khác, cần chuyển đổi tọa độ cho đúng. Để giữ **nền toàn màn hình** nhưng cho nút điều khiển nằm trong safe area, nên đặt background ngoài `SafeAreaRoot` và các nút bên trong.

**Safe area chỉ xử lý bố cục UI**, không tự dịch camera world, không bảo đảm nhân vật không bị che bởi HUD. Đối với thiết kế game, dành thêm vùng màn hình cho HUD và kiểm tra `WorldToViewportPoint`/framing theo khoảng trống thực còn lại.

## 9. Cinemachine: dùng công cụ trước khi viết mọi thứ từ đầu

Nếu dự án sử dụng **Cinemachine**, nhóm có thể cấu hình camera follow, aim, damping và xử lý obstruction qua các component/extension có sẵn. Tên và cách lắp ghép **khác nhau theo phiên bản package**:

| Vấn đề | Cinemachine 2.x (khái quát) | Cinemachine 3.x (khái quát) |
| --- | --- | --- |
| Camera điều khiển ảo | `CinemachineVirtualCamera` | `CinemachineCamera` |
| Tránh/giảm vật cản đường nhìn | `CinemachineCollider` extension | Các component như `CinemachineDeoccluder` / `CinemachineDecollider` tùy package |
| Giữ góc nhìn/chủ thể trong khung | Composer/Framing Transposer hoặc thiết lập Follow/Aim | Composer/Position Composer, Rotation Composer và thành phần Follow/Aim tương ứng |
| Giới hạn camera trong khu vực | Confiner hoặc Confiner2D | Confiner tương ứng theo phiên bản |

**Cách triển khai có kiểm soát:** cài đúng phiên bản Cinemachine, tạo camera theo hướng dẫn package, gán Follow/LookAt, khai báo layer vật cản, chọn phương pháp tránh occlusion, kiểm tra damping và xem Game view. Tránh dán một script custom ghi `Camera.transform.position` **cùng lúc** với Cinemachine Brain đang điều khiển camera đó; hai hệ sẽ tranh quyền cập nhật và gây rung.

Cinemachine xử lý nhiều trường hợp thông dụng, nhưng vẫn cần tự quyết định gameplay: khi gần tường nên zoom sát hay làm trong suốt vật cản? Có cho đổi vai không? Có muốn giữ cả hai nhân vật trong khung? Khi teleport phải làm mới trạng thái damping ở đâu? **Công cụ camera không tự quyết định trải nghiệm thay nhà thiết kế.**

## 10. Kiểm thử trong một scene đại diện

### 10.1. Chuẩn bị

1. Tạo scene `CameraObstructionLab` với Player cao khoảng 2 đơn vị, hành lang có hai tường, một cột sát lối đi và trần thấp.
2. Gắn `ObstructionAwareCamera` lên Main Camera; đặt các collider môi trường trên layer `CameraObstacle`; **không** đưa collider Player vào mask này.
3. Gắn `TargetFrameProbe` lên GameObject debug, chọn camera và một Transform tại ngực/đầu Player, đặt margin = `0.1`.
4. Thêm một cánh cửa mở được, một điểm teleport, một phòng rộng, một bức tường **chỉ có Renderer nhưng không có Collider**, và một vật cản chỉ có Collider mà không có Renderer.
5. Thêm Canvas với UI góc trên và dùng `SafeAreaFitter` cho nhóm nút trong safe area; thử các tỉ lệ `16:9`, `21:9`, `9:16` trong Game view.
6. Bật Gizmos, quan sát Console và dùng Profiler để kiểm tra số truy vấn vật lý cùng độ mượt camera.

### 10.2. Ma trận ca kiểm tra

| Ca | Tình huống | Điều cần thấy |
| --- | --- | --- |
| A | Người chơi ở khu vực trống | Camera đạt offset mong muốn, không báo obstruction |
| B | Người chơi đi lùi sát tường | Camera tiến gần đủ nhanh để không nằm xuyên sau tường |
| C | Đi qua cột sát đường camera | SphereCast xét độ dày; không chỉ dựa ray tâm |
| D | Thoát khỏi hành lang | Camera lùi ra **mượt**, không bật đột ngột |
| E | Đi vào góc tường, pivot ở trong collider | Có cảnh báo overlap; cần sửa pivot/spawn, cast không được coi là giải pháp đủ |
| F | Camera bị ép gần nhân vật | Kiểm tra near clipping, mesh nhân vật và góc near plane |
| G | Vật cản chỉ có Renderer | Vẫn có thể che nhân vật dù physics query không hit; cần thiết kế collider/fade |
| H | Vật chỉ có Collider | Có thể chặn cast dù không nhìn thấy; xem layer và quyền sở hữu collider |
| I | Teleport Player qua xa | Reset damping/trạng thái camera để tránh cảm giác kéo dài |
| J | Tỉ lệ 9:16, 21:9 và safe area mobile | Nhân vật giữ framing chấp nhận được; nút UI không nằm ở vùng khuyết |
| K | Player dùng Rigidbody và FPS thay đổi | Không rung rõ khi target/camera có lịch cập nhật và interpolation hợp lý |

**Quan sát theo dữ liệu:** ghi lại vị trí camera, khoảng cách tới pivot, `hit.distance`, viewport `x/y/z` và số lần camera phải kéo vào. Không kết luận “hết clipping” chỉ sau khi đi qua một vị trí mở; thử góc tường, cột, trần thấp, thay FOV và aspect.

### 10.3. Hiệu năng trên thiết bị đích

- Một camera dùng một vài truy vấn physics mỗi frame thường không phải nút thắt lớn, nhưng game có nhiều camera spectator, camera local multiplayer hoặc rất nhiều vật cản sẽ cần đo thực tế.
- Giới hạn `LayerMask`, khoảng cast và loại Trigger theo nhu cầu; đừng log liên tục trong `LateUpdate`.
- Với shader fade vật cản, tránh tạo **Material instance mới mỗi frame**; dùng cơ chế quản lý material/`MaterialPropertyBlock` đúng pipeline và hoàn nguyên trạng thái.
- Profile **CPU Physics**, camera, rendering, GC Alloc, overdraw và GPU trên build/thiết bị mục tiêu. Camera rung có thể đến từ frame pacing, không nhất thiết do thuật toán SmoothDamp.

## 11. Bài tập áp dụng và tự đối chiếu

**Bối cảnh:** Game `MiniRunner 3D` có nhân vật cao 2 đơn vị, camera góc nhìn thứ ba ở cách pivot **4 đơn vị** khi không bị cản. Một tường phẳng nằm trên đường từ pivot tới camera tại khoảng cách **2,2 đơn vị tính từ pivot**. Camera có near plane `0.3`, FOV dọc `60°`, aspect `16:9`; dùng SphereCast bán kính `0.25` và safety gap `0.05`. Có phiên bản mobile màn hình dọc cần giữ nút nhảy ở vùng an toàn.

### Đề bài

1. Vì sao Raycast trên đường tâm không đủ để bảo vệ toàn bộ gần-camera plane? Tính nửa chiều cao và nửa chiều rộng near plane.
2. Nếu SphereCast phát hiện tường ở quãng dịch chuyển tâm xấp xỉ `2,2 - 0,25` đơn vị (giả định hình học tường phẳng vuông góc, chưa chồng lấn lúc bắt đầu), vị trí cho phép sau khi trừ gap là bao nhiêu?
3. Viết chính sách xử lý khi tường tiến lại gần camera: vì sao thường **kéo camera vào nhanh** nhưng **trả ra mượt**?
4. Dùng `WorldToViewportPoint` kiểm tra đầu Player có nằm trong vùng x/y từ `0.1` đến `0.9`; điều kiện nào cho biết điểm đang phía sau camera?
5. Tạo scene có cột, góc tường và tường chỉ có Renderer để tìm giới hạn của physics query. Đề xuất cách xử lý occlusion của tường không có Collider.
6. Áp dụng `Screen.safeArea` cho UI mobile. Giải thích vì sao nó không tự sửa framing của Player trong camera world.
7. Thử thay camera custom bằng Cinemachine theo phiên bản package đang dùng; so sánh cách xử lý cản, độ mượt và công sức cấu hình.

### Tự đối chiếu

- Near plane có nửa chiều cao `0.3 × tan(30°) ≈ 0.173` và nửa chiều rộng `0.173 × 16/9 ≈ 0.308`. Một ray đơn có thể không chạm tường dù góc near plane chạm.
- Với giả định trong đề, sphere chạm ở khoảng **1,95 đơn vị dịch chuyển tâm**; trừ gap 0,05 còn **1,90 đơn vị**. Không nhầm `hit.distance` với khoảng cách đến `hit.point`.
- Camera cần rút vào trước tường nhanh để giảm xuyên hình học; khi hết cản, làm mượt khoảng cách trả ra để người chơi không thấy cú giật.
- Điểm có `viewport.z > 0` mới ở **phía trước** camera; x/y trong vùng an toàn không chứng minh điểm không bị vật cản che.
- Một Renderer không có Collider không bị SphereCast phát hiện. Có thể bổ sung collider phục vụ camera theo policy hoặc dùng phép kiểm tra/rendering và chiến lược fade phù hợp.
- `Screen.safeArea` là vùng an toàn **cho bố cục UI theo pixel**, không tự điều khiển camera thế giới.

## 12. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Hướng khắc phục |
| --- | --- | --- |
| Camera xuyên tường | Chỉ dùng follow Transform, thiếu kiểm tra cản | Cast từ pivot tới vị trí mong muốn, giới hạn khoảng cách |
| Tường che nhân vật dù raycast không hit | Ray tâm quá hẹp hoặc Renderer không có Collider | Shape Cast, kiểm tra collider/layer hoặc chiến lược fade |
| Camera bị đẩy sát nhân vật liên tục | Cast radius quá lớn, mask chứa Player/Trigger | Chỉnh mask và radius theo không gian gần camera |
| Ở góc hẹp camera vẫn cắt tường | Near plane rộng hơn phép probe, pivot overlap hoặc camera ép quá gần | Kiểm tra near plane, hình cast, vị trí pivot, chuyển góc/fade |
| Camera bật ra giật khi thoát cửa | Đưa cả pull-in và return về ngay lập tức | Vào nhanh, quay về theo SmoothDamp có state |
| Nhân vật đứng giữa nhưng đầu bị cắt | Framing chỉ xét chân/pivot model, near clipping hoặc headroom | Chọn anchor và kiểm tra bounds/viewport |
| Camera rung khi theo Rigidbody | Camera/target cập nhật không đồng bộ; hai hệ cùng ghi Transform | Rigidbody interpolation, LateUpdate và một owner camera |
| Ở màn hình dọc nhân vật/địch ra ngoài khung | Chỉ tối ưu bố cục cho 16:9 | Thử 9:16, điều chỉnh FOV/ortho size, look-ahead và vùng quan trọng |
| HUD bị notch che | Không áp safe area hoặc UI nằm ngoài SafeAreaRoot | Dùng Screen.safeArea, kiểm tra anchor và xoay thiết bị |
| Khi bật Cinemachine camera custom bị “giật ngược” | Cinemachine Brain và custom script cùng điều khiển camera | Chọn một owner vị trí cuối, đưa behavior vào pipeline phù hợp |
| Xa camera xuất hiện mất mesh / z-fighting | Far clip sai hoặc near/far range quá cực đoan | Chỉnh clipping range, hình học, LOD và shader |

## 13. Ghi nhớ

Một camera tốt phải thỏa mãn đồng thời ba điều: **không xuyên vật cản quan trọng**, **không cắt hình học ngoài ý muốn** và **giữ chủ thể ở bố cục có thể chơi được**. Giải quyết theo đúng tầng:

1. **Physics query + chính sách camera** cho tường và vật cản.
2. **Camera clipping plane, frustum và rendering** cho hình ảnh bị cắt hoặc thiếu chính xác chiều sâu.
3. **Viewport, FOV/orthographic size, look-ahead và safe area** cho bố cục đa thiết bị.

Thiết kế thành một hệ thống có chủ sở hữu rõ — camera custom hoặc Cinemachine — rồi kiểm tra ở hành lang hẹp, góc tường, lúc teleport, khi FPS biến động và trên build/thiết bị đích. **Camera obstruction và clipping không có một thông số duy nhất sửa được mọi trường hợp.**

### Tài liệu Unity chính thức

- [Unity Scripting API — Camera](https://docs.unity3d.com/ScriptReference/Camera.html)
- [Unity Scripting API — Camera.WorldToViewportPoint](https://docs.unity3d.com/ScriptReference/Camera.WorldToViewportPoint.html)
- [Unity Scripting API — Physics.SphereCast](https://docs.unity3d.com/ScriptReference/Physics.SphereCast.html)
- [Unity Scripting API — Physics.CheckSphere](https://docs.unity3d.com/ScriptReference/Physics.CheckSphere.html)
- [Unity Scripting API — Screen.safeArea](https://docs.unity3d.com/ScriptReference/Screen-safeArea.html)
- [Unity Scripting API — Mathf.SmoothDamp](https://docs.unity3d.com/ScriptReference/Mathf.SmoothDamp.html)
- [Unity Manual — Camera component](https://docs.unity3d.com/Manual/class-Camera.html)
- [Unity Manual — Cinemachine package documentation](https://docs.unity3d.com/Packages/com.unity.cinemachine@latest)
