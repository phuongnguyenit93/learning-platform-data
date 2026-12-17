# Sử dụng nội suy, làm mượt và chuyển động theo thời gian trong Unity

## 1. Bài toán và mục tiêu

Trong game Unity, cùng một yêu cầu “cho vật thể chuyển động mượt” có thể mang nhiều ý nghĩa: mở cửa **trong đúng 2 giây**, đẩy nhân vật **với vận tốc tối đa 5 đơn vị/giây**, để camera **đuổi theo nhân vật mà không giật**, hoặc xoay tháp súng **về mục tiêu với giới hạn 90°/giây**. Các cách này không nên dùng chung một công thức.

Trong chương **Toán chuyển động** của module **GAME_UNITY**, bài học tập trung vào phép nội suy, độ mượt và cách đo thời gian khi điều khiển `GameObject`, `Transform`, `MonoBehaviour` và `Rigidbody` bằng C#.

Sau bài học, người học có thể:

- Giải thích vai trò của `Lerp`, `MoveTowards`, `SmoothDamp`, `Slerp` và các biến thể cho góc.
- Chọn đúng phương pháp theo **thời lượng**, **tốc độ** hoặc **đặc tính đuổi mục tiêu**.
- Sử dụng `Time.deltaTime`, `Time.fixedDeltaTime` và `Time.unscaledDeltaTime` đúng ngữ cảnh.
- Tránh các lỗi “Lerp mãi không tới”, thay đổi tốc độ theo FPS, quay vòng dài qua 360° và làm hỏng tương tác vật lý.
- Xây ví dụ chuyển động có thể chạy trong scene và kiểm tra trên FPS khác nhau.

## 2. Độ dài, thời gian và tham số nội suy

### 2.1. Chuyển động theo đơn vị/giây

Nếu vận tốc vô hướng là `v` đơn vị/giây và khoảng thời gian thực thi cập nhật là `Δt` giây, quãng đường lý tưởng:

\[
\Delta s = v \cdot \Delta t
\]

Ví dụ: tốc độ 4 đơn vị/giây trong 0,25 giây tương ứng quãng đường 1 đơn vị. Trong `Update()`, viết:

```csharp
transform.position += Vector3.right * speed * Time.deltaTime;
```

`Time.deltaTime` là khoảng thời gian **đã scale theo `Time.timeScale`** của frame tương ứng. Nó giúp chuyển động bớt phụ thuộc FPS, nhưng không bảo đảm mọi phép mô phỏng trở nên hoàn toàn độc lập FPS: va chạm, sai số tích phân, việc lấy input và thời điểm chạy callback vẫn quan trọng.

### 2.2. Nội suy giữa hai giá trị

Nội suy tuyến tính từ giá trị `a` đến `b` với tham số `t`:

\[
L(a,b,t)=a+(b-a)t
\]

Với `t=0` ta được `a`, `t=1` ta được `b`, và `t=0.25` ta đi một phần tư quãng từ `a` đến `b`. Trong Unity:

```csharp
float number = Mathf.Lerp(10f, 30f, 0.25f); // 15
Vector3 point = Vector3.Lerp(
    new Vector3(0f, 0f, 0f),
    new Vector3(12f, 0f, 0f),
    0.25f); // (3, 0, 0)
```

`Mathf.Lerp` và `Vector3.Lerp` **clamp `t` vào [0,1]**; để cố ý ngoại suy ra ngoài khoảng, sử dụng `LerpUnclamped` thích hợp. `t` là **tỉ lệ hoàn thành**, không phải mặc định là số giây.

## 3. Lerp để đến đích trong thời lượng cố định

Giả sử cánh cửa chạy từ `A` đến `B` trong đúng `duration = 2` giây **thời gian game**. Cần ghi lại điểm đầu rồi tính:

\[
t = \operatorname{Clamp01}\left(\frac{\text{elapsed}}{\text{duration}}\right),\qquad
p(t)=\operatorname{Lerp}(A,B,t)
\]

### 3.1. Script TimedMover.cs

```csharp
using UnityEngine;

namespace MiniRunner.Movement
{
    public sealed class TimedMover : MonoBehaviour
    {
        [SerializeField, Min(0.01f)]
        private float _duration = 2f;

        private Vector3 _from;
        private Vector3 _to;
        private float _elapsed;
        private bool _moving;

        public void MoveTo(Vector3 targetWorldPosition)
        {
            _from = transform.position;
            _to = targetWorldPosition;
            _elapsed = 0f;
            _moving = true;
        }

        private void Update()
        {
            if (!_moving)
            {
                return;
            }

            _elapsed += Time.deltaTime;
            float t = Mathf.Clamp01(_elapsed / _duration);
            transform.position = Vector3.Lerp(_from, _to, t);

            if (t >= 1f)
            {
                transform.position = _to;
                _moving = false;
            }
        }
    }
}
```

Gọi `MoveTo(target.position)` từ một controller khi cần bắt đầu hành trình. Mỗi lần gọi, script chụp **vị trí bắt đầu hiện tại**; nếu gọi `MoveTo` liên tục trong `Update`, bộ đếm sẽ bị đặt lại và vật thể không hoàn thành chuyển động. Mẫu này **chụp vị trí đích** tại thời điểm bắt đầu; nếu mục tiêu di chuyển liên tục, cần quyết định có khởi tạo lại hành trình hay sử dụng một phương pháp đuổi theo.

Khi `Time.timeScale = 0`, `deltaTime` bằng 0 nên cửa dừng theo thời gian game. Nếu cửa là giao diện cần tiếp tục khi pause, đổi sang `Time.unscaledDeltaTime` theo chính sách UI.

### 3.2. Lỗi quen thuộc: Lerp vị trí hiện tại mỗi frame

```csharp
// Không dùng nếu yêu cầu là "đến đích chính xác sau 2 giây".
transform.position = Vector3.Lerp(
    transform.position, target.position, 0.1f);
```

Mỗi frame, điểm đầu **thay đổi** và đối tượng chỉ đi 10% khoảng cách **còn lại**. Đây là kiểu tiếp cận tiệm cận: khoảng cách thường ngày càng nhỏ nhưng không đảm bảo đến đích vào một thời điểm cố định. Ngoài ra tốc độ phụ thuộc số frame vì 0,1 được áp dụng **mỗi frame**, không theo giây.

Tương tự, viết `Vector3.Lerp(current, target, speed * Time.deltaTime)` không tạo ra chuyển động với tốc độ cố định `speed`. Nếu đang cách mục tiêu 100 đơn vị, nó di chuyển nhanh hơn khi chỉ cách 1 đơn vị, vì mỗi frame đi một **tỉ lệ khoảng cách**.

## 4. MoveTowards để di chuyển với tốc độ giới hạn

`Vector3.MoveTowards(current, target, maxDistanceDelta)` tiến về đích tối đa `maxDistanceDelta` đơn vị mỗi lần gọi và **không vượt qua đích** khi delta không âm. Nếu muốn tốc độ `speed` đơn vị game/giây:

```csharp
using UnityEngine;

namespace MiniRunner.Movement
{
    public sealed class ConstantSpeedFollower : MonoBehaviour
    {
        [SerializeField] private Transform _target;
        [SerializeField, Min(0f)] private float _speed = 4f;

        private void Update()
        {
            if (_target == null)
            {
                return;
            }

            float maxStep = _speed * Time.deltaTime;
            transform.position = Vector3.MoveTowards(
                transform.position, _target.position, maxStep);
        }
    }
}
```

Nếu khoảng cách đến đích là 12 đơn vị và `speed = 4`, thời gian đi xấp xỉ 3 giây **khi đích đứng yên**, không tính các hiệu ứng bên ngoài. Nếu đích di chuyển, thời gian bắt kịp không cố định. `MoveTowards` giảm bước cuối để dừng đúng tại đích mà không vượt qua.

Với số vô hướng có `Mathf.MoveTowards`; với góc có `Mathf.MoveTowardsAngle` để xử lý quãng quay ngắn qua ranh giới 0°/360°. Đừng gọi `MoveTowards` với delta âm khi muốn di chuyển về đích: Unity có hành vi chuyển **ra xa** mục tiêu với giá trị âm.

## 5. Làm mượt theo quán tính bằng SmoothDamp

Camera thường cần bắt kịp nhân vật dần dần, tránh thay vận tốc đột ngột. `Vector3.SmoothDamp` tính vị trí mới từ vị trí hiện tại, đích và **vận tốc nội bộ giữ qua các frame**; kết quả gần dạng lò xo giảm chấn tới hạn.

```csharp
using UnityEngine;

namespace MiniRunner.Movement
{
    public sealed class SmoothCameraFollow : MonoBehaviour
    {
        [SerializeField] private Transform _target;
        [SerializeField] private Vector3 _worldOffset =
            new Vector3(0f, 3f, -8f);
        [SerializeField, Min(0.01f)]
        private float _smoothTime = 0.3f;
        [SerializeField, Min(0f)]
        private float _maxSpeed = 100f;

        private Vector3 _velocity;

        private void LateUpdate()
        {
            if (_target == null)
            {
                return;
            }

            Vector3 desired = _target.position + _worldOffset;
            transform.position = Vector3.SmoothDamp(
                transform.position,
                desired,
                ref _velocity,
                _smoothTime,
                _maxSpeed,
                Time.deltaTime);
        }

        public void SnapToTarget()
        {
            if (_target == null)
            {
                return;
            }

            _velocity = Vector3.zero;
            transform.position = _target.position + _worldOffset;
        }
    }
}
```

**Vì sao dùng `LateUpdate`?** Với camera bám theo một nhân vật được cập nhật trong `Update`, `LateUpdate` thường cho camera đọc vị trí đã cập nhật của nhân vật trong frame đó. Nếu nhân vật dùng Rigidbody trong fixed step, cần xem xét **Rigidbody interpolation** và thời điểm hiển thị để giảm rung hình.

Những điều quan trọng:

- `smoothTime` là **thang thời gian xấp xỉ để tiếp cận mục tiêu**, **không** có nghĩa “đến chính xác sau `smoothTime` giây”.
- Biến `_velocity` phải được giữ **qua các frame** bằng `ref`. Nếu đặt thành `Vector3.zero` trong mỗi `LateUpdate`, chuyển động sẽ mất trạng thái làm mượt.
- `maxSpeed` giới hạn vận tốc làm mượt theo thuật toán; nó không đồng nghĩa đối tượng luôn di chuyển với vận tốc đúng bằng `maxSpeed`.
- Khi teleport, respawn hoặc đổi scene, hãy gọi `SnapToTarget` hoặc làm mới `_velocity` để camera không trượt qua cả quãng đường dài ngoài ý muốn.
- `SmoothDamp` được thiết kế để tiếp cận mượt, tránh overshoot trong điều kiện sử dụng thông thường; nó không phải solver vật lý và không thay thế va chạm.

### 5.1. Làm mượt không đồng nghĩa nội suy thời lượng cố định

| Mục tiêu thiết kế | API thường phù hợp | Đặc tính |
| --- | --- | --- |
| Cửa mở trong đúng 2 giây | `Vector3.Lerp` với `elapsed / duration` | Thời lượng cố định, dừng ở t = 1 |
| Vật phẩm bay tới điểm đích với tốc độ 4 đơn vị/s | `Vector3.MoveTowards` | Tốc độ giới hạn, không vượt đích |
| Camera theo nhân vật êm, giảm tốc gần đích | `Vector3.SmoothDamp` | Chuyển động giảm chấn, giữ velocity state |
| Một giá trị UI tiến đến mục tiêu theo quán tính | `Mathf.SmoothDamp` | Làm mượt float, có biến vận tốc |

Nếu yêu cầu là **camera phải cách nhân vật đúng 0,5 mét sau 0,3 giây**, cần ràng buộc khác cụ thể hơn; `SmoothDamp` chỉ cho cảm giác chuyển tiếp, không cam kết deadline.

## 6. Nội suy “đuổi theo” ổn định theo thời gian thực

Đôi khi bạn muốn hành vi giảm khoảng cách theo tỉ lệ (exponential smoothing), nhưng không muốn cảm giác thay đổi giữa 30 FPS và 120 FPS. Một cách phổ biến là dùng:

\[
\alpha = 1-e^{-\lambda \Delta t},\qquad
p_{\text{new}}=\operatorname{Lerp}(p_{\text{current}},p_{\text{target}},\alpha)
\]

Trong đó `λ > 0` là hệ số đáp ứng tính theo 1/giây: `λ` càng lớn, bám càng nhanh.

```csharp
// Đặt trong Update, với followStrength > 0.
float alpha = 1f - Mathf.Exp(-followStrength * Time.deltaTime);
transform.position = Vector3.Lerp(
    transform.position, target.position, alpha);
```

**Ý nghĩa:** nếu mục tiêu đứng yên, khoảng cách còn lại lý tưởng sau `t` giây xấp xỉ `e^{-λt}` lần khoảng cách ban đầu. Ví dụ `λ = 4`, sau 0,5 giây, khoảng cách còn khoảng `e^{-2} ≈ 13,5%`. Đây vẫn là tiến gần **tiệm cận**, không tới chính xác tại một deadline.

`Mathf.Exp` cần `using UnityEngine;`. Phép làm mượt này thích hợp cho nhiều UI và chuyển động hình ảnh. Nếu việc đuổi theo cần “cảm giác quán tính” có velocity riêng, `SmoothDamp` biểu đạt mục tiêu tốt hơn. Không nên dùng trực tiếp công thức để sửa vị trí Rigidbody động mỗi `Update` mà không thiết kế cách tích hợp vật lý.

## 7. Làm mượt góc quay và Quaternion

### 7.1. Góc 0° và 360° là cùng một hướng

Không nên dùng `Mathf.Lerp(350f, 10f, t)` nếu muốn quay **đường ngắn nhất**: nội suy số học có thể đi ngược 340°. Dùng:

```csharp
float angle = Mathf.LerpAngle(350f, 10f, 0.5f);
// Kết quả tương đương 0 độ (có thể biểu diễn là 360).
```

Các lựa chọn:

- `Mathf.LerpAngle(a,b,t)`: chuyển góc theo **tỉ lệ hoàn thành**, chọn đường ngắn.
- `Mathf.MoveTowardsAngle(a,b,maxDelta)`: quay tối đa `maxDelta` **độ mỗi lần gọi**, chọn đường ngắn.
- `Mathf.SmoothDampAngle(current,target,ref velocity,smoothTime)`: góc thay đổi mượt với vận tốc góc được giữ qua các frame.
- `Mathf.DeltaAngle(a,b)`: khoảng quay có dấu ngắn nhất từ góc a tới b.

### 7.2. Quay 3D bằng Quaternion

Đối với rotation 3D, ưu tiên `Quaternion` thay vì nội suy từng thành phần Euler. Ví dụ quay một tháp súng về hướng mục tiêu với tốc độ góc giới hạn:

```csharp
using UnityEngine;

namespace MiniRunner.Movement
{
    public sealed class TurretTurn : MonoBehaviour
    {
        [SerializeField] private Transform _target;
        [SerializeField, Min(0f)] private float _degreesPerSecond = 90f;

        private void Update()
        {
            if (_target == null)
            {
                return;
            }

            Vector3 direction = _target.position - transform.position;
            direction.y = 0f; // Giả định tháp chỉ quay quanh trục Y thế giới.

            if (direction.sqrMagnitude < 0.000001f)
            {
                return;
            }

            Quaternion desired = Quaternion.LookRotation(direction);
            transform.rotation = Quaternion.RotateTowards(
                transform.rotation,
                desired,
                _degreesPerSecond * Time.deltaTime);
        }
    }
}
```

`Quaternion.LookRotation` định hướng trục local +Z theo vector hướng cung cấp; nếu model của bạn thiết kế nòng súng theo local +X thì cần thêm offset rotation hoặc đặt lại hierarchy cho hợp lý.

Để quay từ A đến B theo tỉ lệ `t`, dùng `Quaternion.Slerp(a,b,t)`; đây là phép nội suy cầu cho rotation. Nếu muốn hoàn tất trong 2 giây, phải lưu **rotation bắt đầu**, **rotation đích** rồi tính `t = elapsed / 2f`. Đừng dùng `Quaternion.Slerp(transform.rotation, desired, 0.1f)` mỗi frame rồi nhầm với “2 giây quay xong”.

## 8. Easing: tốc độ không nhất thiết đều từ đầu đến cuối

`Lerp` với `t` tuyến tính theo thời gian tạo chuyển động **vận tốc đều** giữa hai đầu, bắt đầu/dừng khá đột ngột. Với cửa, camera cinematic và giao diện, người thiết kế thường muốn **ease-in** (khởi đầu chậm), **ease-out** (kết thúc chậm) hoặc cả hai.

Ví dụ hàm `smoothstep` có vận tốc đầu và cuối bằng 0:

\[
u = t^2(3-2t), \qquad 0\le t\le 1
\]

```csharp
float t = Mathf.Clamp01(elapsed / duration);
float easedT = t * t * (3f - 2f * t);
transform.position = Vector3.Lerp(start, end, easedT);
```

Đường đi vẫn từ `start` đến `end` và hoàn tất tại `duration`; điều thay đổi là **phân bố tốc độ theo thời gian**. Với tốc độ đều, dùng `t` thay vì `easedT`.

### 8.1. AnimationCurve cho người thiết kế điều chỉnh

Unity có `AnimationCurve` để tác giả chỉnh easing trong Inspector:

```csharp
[SerializeField] private AnimationCurve _ease =
    AnimationCurve.EaseInOut(0f, 0f, 1f, 1f);

// Trong hàm cập nhật hành trình:
float t = Mathf.Clamp01(elapsed / duration);
float curveT = _ease.Evaluate(t);
Vector3 position = Vector3.Lerp(start, end, curveT);
```

Với `Vector3.Lerp`, giá trị curve ngoài [0,1] sẽ bị clamp. Nếu **cố ý muốn overshoot**, dùng `Vector3.LerpUnclamped` và thiết kế việc vượt đích/điểm cuối rõ ràng; không áp dụng tùy tiện cho nhân vật cần tuân thủ va chạm. Khi kiểm thử, xác nhận curve có giá trị đúng ở `t=0` và `t=1` nếu cần giữ điểm đầu/cuối.

## 9. Chọn thời gian và callback đúng trong Unity

| Bối cảnh | Cách đo thời gian / callback | Lưu ý |
| --- | --- | --- |
| Chuyển động `Transform` không dùng physics | `Update` + `Time.deltaTime` | Chịu `timeScale`, thường hợp gameplay |
| Camera follow | `LateUpdate` + `Time.deltaTime` | Theo sau đối tượng được cập nhật trong frame |
| Vật thể điều khiển qua Rigidbody | `FixedUpdate` + `Time.fixedDeltaTime` | Dùng API Rigidbody, không tự ghi Transform bừa bãi |
| HUD, fade, menu chạy cả khi Pause | `Update` + `Time.unscaledDeltaTime` | Không bị dừng bởi `timeScale=0` |
| Chuyển động cinematic theo đồng hồ riêng | Clock được controller truyền vào | Chủ động quyết định pause, slow motion, skip |

**`Time.timeScale`:** khi bằng 0, `deltaTime` bằng 0 nhưng `Update` vẫn có thể được gọi; `FixedUpdate` theo cơ chế tự động thường không chạy. Khi slow motion (`timeScale=0.25`), chuyển động theo `deltaTime` tiến chậm hơn theo thời gian thực; UI dùng `unscaledDeltaTime` vẫn tiến bình thường.

**`FixedUpdate` không đồng nghĩa một frame render:** có thể chạy nhiều lần hoặc không chạy trong một frame, tùy tiến độ mô phỏng. Không nhân cả `Time.fixedDeltaTime` lẫn `Time.deltaTime` trong cùng phép tính vận tốc. Nếu bạn tự thay đổi `Time.fixedDeltaTime` khi slow motion, hãy đo chi phí Physics để lựa chọn bước phù hợp.

### 9.1. Rigidbody và tương tác vật lý

Nếu đối tượng có `Rigidbody` chịu va chạm, di chuyển bằng `transform.position += ...` trong `Update` có thể làm vị trí lệch so với mô phỏng và gây rung hình. Với **kinematic Rigidbody**, `Rigidbody.MovePosition` trong `FixedUpdate` thường phù hợp cho hành trình điều khiển:

```csharp
using UnityEngine;

namespace MiniRunner.Movement
{
    [RequireComponent(typeof(Rigidbody))]
    public sealed class KinematicMover : MonoBehaviour
    {
        [SerializeField] private Transform _target;
        [SerializeField, Min(0f)] private float _speed = 4f;

        private Rigidbody _body;

        private void Awake()
        {
            _body = GetComponent<Rigidbody>();
            _body.isKinematic = true; // Theo chính sách của ví dụ này.
        }

        private void FixedUpdate()
        {
            if (_target == null)
            {
                return;
            }

            Vector3 next = Vector3.MoveTowards(
                _body.position,
                _target.position,
                _speed * Time.fixedDeltaTime);

            _body.MovePosition(next);
        }
    }
}
```

Ví dụ dùng **physics 3D**; với game 2D sử dụng `Rigidbody2D` và `Rigidbody2D.MovePosition` cùng `Vector2`. Với Rigidbody **dynamic**, cách điều khiển dựa trên vận tốc, lực hoặc các ràng buộc vật lý thường phù hợp hơn, tùy gameplay. `MovePosition` **không phải bảo đảm tự tránh mọi vật cản**: cần kiểm tra collider, collision detection mode, layer và thiết kế tương tác. Có thể bật **Rigidbody interpolation** để cải thiện hình ảnh giữa các bước fixed.

## 10. Thực hành trong scene: ba kiểu di chuyển

Tạo scene `MovementMathDemo` và bố trí ba object tại X = 0, ba marker mục tiêu tại X = 12. Sử dụng một GameObject controller hoặc UI Buttons để gọi các phương thức:

1. **Object A — TimedMover:** đặt duration = 3 giây; khi bấm Start, gọi `MoveTo(new Vector3(12f, 0f, 0f))`.
2. **Object B — ConstantSpeedFollower:** đặt `speed = 4`, gán target tại X = 12.
3. **Object C — SmoothCameraFollow:** gán target có thể thay đổi vị trí và offset = (0,0,0), `smoothTime = 0.3`; chọn một object giả làm camera follow nếu không muốn di chuyển camera scene.

Quan sát:

| Mốc | Object A (Lerp 3 giây) | Object B (MoveTowards, 4 đơn vị/giây) | Object C (SmoothDamp) |
| --- | --- | --- | --- |
| Ban đầu | X = 0 | X = 0 | X = 0 (sau khi khởi tạo đúng) |
| Sau 0,75 giây game | X ≈ 3 | X ≈ 3 | Tiến theo giảm chấn, **không nhất thiết X = 3** |
| Sau 3 giây game | X = 12 | X = 12 | Thường gần 12; không có cam kết đến đích đúng thời hạn |
| Khi đổi target từ X = 12 sang X = 15 lúc đang di chuyển | Không tự đổi đích đã chụp; cần gọi lại `MoveTo` | Tiếp tục theo vị trí target hiện tại | Tiếp tục bám mượt target hiện tại |

Với Object C, nên cho target di chuyển để nhận ra đặc tính follow. Không đưa kết quả `SmoothDamp` vào bảng như một giá trị tuyến tính bắt buộc.

### 10.1. Chạy thử với FPS và thời gian

Kiểm thử ít nhất các trường hợp:

- 30 FPS, 60 FPS và FPS biến động: hành trình của Object A/B vẫn có thời lượng hoặc tốc độ xấp xỉ theo thiết kế (sai số giới hạn bởi frame).
- `Time.timeScale = 0.5f`: gameplay theo `deltaTime` chậm lại theo giây thực; không đổi duration đã cấu hình theo **giây game**.
- `Time.timeScale = 0f`: A/B và follow theo scaled time dừng; một UI dùng `unscaledDeltaTime` vẫn hoạt động.
- Target biến mất hoặc `Destroy` giữa chừng: follower không cố truy cập tham chiếu đã hủy.
- Teleport target 100 đơn vị: camera dùng `SmoothDamp` có thể “đuổi dài”; cân nhắc `SnapToTarget` và reset velocity.

Tránh dùng một số FPS cố định để tính `deltaTime`. Trong thực tế có thể giới hạn `Application.targetFrameRate` và dùng Profiler để kiểm tra, nhưng trạng thái VSync, màn hình, nền tảng và tải máy vẫn làm FPS thực tế khác cấu hình.

## 11. Bài tập vận dụng

**Đề bài:** Game `MiniRunner` có một cửa chuyển từ vị trí `A = (0,0,0)` đến `B = (8,0,0)` trong **2 giây thời gian game**. Nhân vật thu thập vật phẩm di chuyển về kho đồ với tốc độ **5 đơn vị world/giây**. Camera bám Player phải mượt khi Player thay đổi hướng; khi chuyển màn hình, UI fade trong **0,4 giây thực** kể cả lúc game pause.

Yêu cầu:

1. Chọn một API cho từng trường hợp: cửa, vật phẩm, camera và fade UI. Nêu đơn vị tham số.
2. Tính vị trí cửa tại `elapsed = 0.5` giây game, dùng nội suy tuyến tính. Tính vị trí tại 0,5 giây **thực** nếu `timeScale = 0.5` và không có easing.
3. Vật phẩm cách kho đồ 12 đơn vị; thời gian lý tưởng để đến kho là bao nhiêu nếu đích không di chuyển?
4. Thay cửa bằng đường ease-in-out `u=t²(3−2t)`. So sánh vị trí cửa tại `t=0.25` với nội suy tuyến tính.
5. Viết mã quay tháp súng về target tối đa 90°/giây, tránh lỗi đi vòng dài ở 0°/360°.
6. Tạo PlayMode demo: làm target của camera teleport, reset velocity rồi so sánh kết quả với không reset; dùng Profiler kiểm tra việc cập nhật vật lý.

**Tự đối chiếu:**

- Cửa dùng `Vector3.Lerp(A,B, elapsed/duration)` với A/B được ghi lại một lần. Ở 0,5 giây **game**: `t = 0.25`, cửa ở `(2,0,0)`.
- Nếu `timeScale = 0.5` trong suốt khoảng 0,5 giây thực, thời gian game tăng xấp xỉ 0,25 giây: `t = 0.125`, cửa ở `(1,0,0)`.
- Vật phẩm dùng `MoveTowards` với `maxDistanceDelta = 5 * Time.deltaTime`; thời gian lý tưởng `12 / 5 = 2.4` giây game.
- Với ease-in-out: `u(0.25)=0.25²(3−2·0.25)=0.15625`, nên vị trí cửa ở X = `8×0.15625=1.25`; tuyến tính ở X = 2.
- Tháp súng 3D dùng `Quaternion.RotateTowards(current,target,90f*Time.deltaTime)` hoặc góc một trục dùng `Mathf.MoveTowardsAngle`.
- Fade UI cần `unscaledDeltaTime` hoặc đồng hồ realtime theo policy; camera nên reset velocity khi teleport nếu không muốn bám chậm kéo dài.

## 12. Lỗi phổ biến và cách xử lý

| Biểu hiện | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Vật thể chạy nhanh ở 120 FPS hơn 30 FPS | Cộng số bước cố định mỗi frame | Nhân lượng dịch chuyển tính theo tốc độ với `deltaTime` |
| Dùng Lerp nhưng không tới đích sau 2 giây | Mỗi frame lấy vị trí hiện tại làm `a` hoặc reset elapsed | Lưu start/end một lần; tính `elapsed / duration` |
| Tốc độ giảm mạnh gần đích dù yêu cầu tốc độ đều | Dùng `Lerp(current,target,k*dt)` | Dùng `MoveTowards(current,target,speed*dt)` |
| Camera giật hoặc đổi hướng gắt | Không có smoothing hoặc đọc vị trí target sai thời điểm | `LateUpdate`, `SmoothDamp`, Rigidbody interpolation nếu phù hợp |
| SmoothDamp không còn mượt | Reset biến `currentVelocity` mỗi frame | Giữ biến velocity qua các lần gọi bằng `ref` |
| Sau respawn camera bay qua cả map | Velocity/đích cũ còn tồn tại | Teleport/snap và reset velocity |
| Góc quay đi vòng dài qua 0°/360° | Nội suy Euler bằng `Mathf.Lerp` | `LerpAngle` / `MoveTowardsAngle` hoặc quaternion |
| Mở menu pause mà hiệu ứng fade đứng yên | UI dùng `Time.deltaTime` | Dùng `unscaledDeltaTime` cho hiệu ứng UI |
| Vật thể Rigidbody rung hoặc xuyên collider | Chỉnh `transform.position` không phù hợp mô phỏng | Điều khiển theo API Rigidbody và lịch `FixedUpdate`, kiểm tra collision mode |
| Dùng AnimationCurve nhưng không overshoot như dự kiến | `Lerp` clamp tham số | Chỉ dùng `LerpUnclamped` nếu thật sự thiết kế ngoại suy |

## 13. Ghi nhớ

Ba câu hỏi giúp chọn đúng phép chuyển động:

1. **“Bao lâu phải đến đích?”** → `Lerp`/`Slerp` với `t=elapsed/duration`, có thể thêm easing.
2. **“Được đi tối đa bao nhiêu đơn vị mỗi giây?”** → `MoveTowards`/`RotateTowards` với bước `speed*deltaTime`.
3. **“Cần bám mục tiêu êm như có quán tính?”** → `SmoothDamp`/`SmoothDampAngle` hoặc exponential smoothing với tham số thời gian rõ.

Khi triển khai bằng `MonoBehaviour`, tiếp tục xác định **đồng hồ scaled/unscaled**, **callback Update/LateUpdate/FixedUpdate**, và **có Rigidbody hay không**. Đó là các yếu tố quyết định chuyển động vừa đúng yêu cầu thiết kế, vừa hoạt động ổn định trong scene/prefab và khi chạy trên thiết bị đích.

### Tài liệu Unity chính thức

- [Vector3.Lerp — Scripting API](https://docs.unity3d.com/ScriptReference/Vector3.Lerp.html)
- [Vector3.MoveTowards — Scripting API](https://docs.unity3d.com/ScriptReference/Vector3.MoveTowards.html)
- [Vector3.SmoothDamp — Scripting API](https://docs.unity3d.com/ScriptReference/Vector3.SmoothDamp.html)
- [Mathf.LerpAngle — Scripting API](https://docs.unity3d.com/ScriptReference/Mathf.LerpAngle.html)
- [Quaternion.Slerp — Scripting API](https://docs.unity3d.com/ScriptReference/Quaternion.Slerp.html)
- [Quaternion.RotateTowards — Scripting API](https://docs.unity3d.com/ScriptReference/Quaternion.RotateTowards.html)
- [Time.deltaTime — Scripting API](https://docs.unity3d.com/ScriptReference/Time-deltaTime.html)
- [Rigidbody.MovePosition — Scripting API](https://docs.unity3d.com/ScriptReference/Rigidbody.MovePosition.html)
- [AnimationCurve — Scripting API](https://docs.unity3d.com/ScriptReference/AnimationCurve.html)
