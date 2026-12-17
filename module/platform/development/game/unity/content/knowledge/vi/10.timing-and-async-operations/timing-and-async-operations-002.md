# Thiết kế chuyển động và bộ đếm độc lập với tốc độ khung hình trong Unity

Trong một trò chơi Unity, số lần `Update()` chạy mỗi giây **không cố định**: có thể là 30, 60, 120 FPS hoặc thay đổi liên tục khi thiết bị phải tải thêm tài nguyên, xử lý vật lý, âm thanh và hình ảnh. Nếu mỗi frame nhân vật đi thêm 0,1 đơn vị, máy chạy 120 FPS sẽ cho nhân vật đi nhanh gấp bốn máy 30 FPS. Tương tự, nếu giảm một bộ đếm đi 1 mỗi frame, thời lượng chờ sẽ phụ thuộc hoàn toàn vào cấu hình và hiệu năng thiết bị.

Bài thuộc chương **Thời gian và bất đồng bộ** của module **GAME_UNITY**. Mục tiêu là thiết kế **chuyển động, thời gian hồi chiêu, đếm ngược và tác vụ chờ** theo đơn vị thời gian thực sự có ý nghĩa, tách logic C# khỏi cơ chế gọi frame của `MonoBehaviour`, đồng thời phân biệt cập nhật hình ảnh với vật lý. Kiến thức này giúp game vận hành nhất quán giữa các Scene, GameObject/prefab và các thiết bị đích.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao tốc độ tính theo **đơn vị/frame** làm hành vi thay đổi theo FPS.
2. Dùng `Time.deltaTime`, `Time.unscaledDeltaTime`, `Time.fixedDeltaTime` và `Time.timeScale` đúng theo chính sách thời gian.
3. Viết chuyển động ở `Update` có vận tốc theo **đơn vị/giây**, giới hạn đầu vào chéo và tránh vượt đích.
4. Tách chuyển động điều khiển bằng Transform khỏi di chuyển qua `Rigidbody` trong `FixedUpdate`.
5. Thiết kế bộ đếm C# nhận `deltaSeconds`, hoàn thành **đúng một lần**, có cách dừng và khởi động lại rõ ràng.
6. Chọn giữa bộ đếm cập nhật từng frame, deadline thời gian thực và coroutine `WaitForSeconds` / `WaitForSecondsRealtime`.
7. Kiểm thử cùng một luật chơi ở 30/60/120 bước mỗi giây, đồng thời hiểu giới hạn của khái niệm “độc lập FPS”.

## 2. Vấn đề của logic phụ thuộc số frame

### 2.1. Chuyển động sai: cộng một khoảng cố định mỗi frame

~~~csharp
using UnityEngine;

public sealed class WrongMovement : MonoBehaviour
{
    private void Update()
    {
        // Sai nếu mong muốn vận tốc không đổi theo giây.
        transform.position += Vector3.forward * 0.1f;
    }
}
~~~

Vì `Update` chạy một lần cho mỗi frame hiển thị, tốc độ theo **đơn vị thế giới/giây** là:

~~~text
Speed = distancePerFrame × framesPerSecond

30 FPS:  0,1 × 30  = 3 đơn vị/giây
60 FPS:  0,1 × 60  = 6 đơn vị/giây
120 FPS: 0,1 × 120 = 12 đơn vị/giây
~~~

Hai người chơi dùng thiết bị khác nhau có thể trải nghiệm tốc độ khác nhau dù chạy **cùng code và cùng scene**. Tương tự, cooldown “đếm 180 frame” kéo dài 6 giây tại 30 FPS nhưng chỉ 1,5 giây tại 120 FPS.

### 2.2. Chuyển động đúng về đơn vị: nhân khoảng thời gian

Nếu muốn tốc độ `speed = 6` đơn vị/giây, quãng đường ở mỗi lần cập nhật là:

\[
\Delta s = v \times \Delta t
\]

Trong đó `v` có đơn vị **đơn vị thế giới/giây** và `Δt` có đơn vị **giây**, nên `Δs` là **đơn vị thế giới**.

~~~csharp
using UnityEngine;

public sealed class ConstantForwardMovement : MonoBehaviour
{
    [SerializeField, Min(0f)] private float speed = 6f;

    private void Update()
    {
        transform.position +=
            Vector3.forward * speed * Time.deltaTime;
    }
}
~~~

Trong điều kiện lý tưởng, tổng thời gian đã trôi qua là 1 giây:

| FPS giả định | Thời gian mỗi frame | Quãng đường mỗi frame tại 6 đơn vị/giây | Tổng trong 1 giây |
| ---: | ---: | ---: | ---: |
| 30 | 1/30 ≈ 0,03333 s | 0,20 | 6 |
| 60 | 1/60 ≈ 0,01667 s | 0,10 | 6 |
| 120 | 1/120 ≈ 0,00833 s | 0,05 | 6 |

Đây là phép tính lý tưởng để hiểu nguyên tắc; trong runtime, `deltaTime` thay đổi, FPS có thể không đạt mức giới hạn, sai số `float` và thời điểm lấy input/va chạm có thể tạo khác biệt nhỏ. **Độc lập với FPS về tốc độ trung bình không đồng nghĩa mô phỏng 100% giống nhau đến từng bit.**

## 3. Những nguồn thời gian cần biết trong Unity

| API | Ý nghĩa thực tế | Ví dụ sử dụng |
| --- | --- | --- |
| `Time.deltaTime` | Khoảng thời gian **game đã scale** giữa các frame; thường đọc trong `Update`. Bị ảnh hưởng bởi `Time.timeScale` và cơ chế giới hạn thời gian bước của Unity. | Di chuyển không dùng physics, cooldown theo thời gian gameplay. |
| `Time.unscaledDeltaTime` | Khoảng thời gian không bị `timeScale` ảnh hưởng; trong `Update` phản ánh thời gian frame không scale. | Đồng hồ UI tiếp tục chạy khi game pause, menu transition. |
| `Time.fixedDeltaTime` | Bước thời gian mô phỏng vật lý được cấu hình. | Di chuyển `Rigidbody` theo bước physics trong `FixedUpdate`. |
| `Time.timeScale` | Hệ số điều chỉnh thời gian gameplay (1 = bình thường; 0 = pause theo scaled time). | Tạm dừng, slow motion. |
| `Time.time` | Thời gian gameplay đã scale kể từ lúc bắt đầu, chịu các quy tắc time của Unity. | So sánh mốc sự kiện theo game time. |
| `Time.unscaledTime` | Thời gian runtime không bị `timeScale` ảnh hưởng. | Mốc thời gian UI/điều khiển không theo pause. |
| `Time.realtimeSinceStartupAsDouble` | Thời gian thực kể từ khi ứng dụng bắt đầu, dạng `double` để dùng mốc thời gian dài có độ chính xác tốt. | Deadline trong phiên chạy hiện tại, đo thời gian đã trôi qua. |
| `Time.frameCount` | Số frame đã render/đếm trong vòng đời ứng dụng, **không phải giây**. | Đo số frame, đánh dấu thao tác trong một frame. |
| `Time.maximumDeltaTime` | Giới hạn thời gian bước được Unity báo/cấp cho một số tính toán thời gian sau frame rất dài. | Hiểu tại sao scaled game time có thể không bám sát wall-clock khi giật nặng. |

**Không có một đồng hồ “đúng cho mọi nhu cầu”.** Trước khi viết timer, hãy hỏi: *thời gian này có dừng khi game pause không, có bị slow motion làm chậm không, có tiếp tục khi GameObject bị tắt không và có cần tính cả khoảng ứng dụng ở background không?*

### 3.1. Time.timeScale thay đổi điều gì?

Với logic dùng `Time.deltaTime`:

- `Time.timeScale = 1f`: trò chơi chạy theo nhịp thời gian scaled thông thường.
- `Time.timeScale = 0.5f`: một giây thời gian thực tương ứng xấp xỉ 0,5 giây gameplay; chuyển động theo `deltaTime` và countdown sẽ **chậm hơn theo đồng hồ thực**.
- `Time.timeScale = 0f`: `deltaTime` thường bằng 0 trong `Update`; chuyển động/timer scaled dừng. `Update` của component đang active vẫn có thể được gọi.
- Logic dùng `Time.unscaledDeltaTime` vẫn nhận thời gian không scale; đây là lựa chọn khi UI cần phản hồi giữa lúc pause.

`Time.timeScale` ảnh hưởng tới scheduling của hệ physics; ở `timeScale = 0`, `FixedUpdate` thông thường không tiếp tục chạy các bước vật lý. Nếu dự án muốn chỉnh slow motion và tần suất physics, cần xem xét `Time.fixedDeltaTime` cùng cấu hình physics, thay vì mặc định chúng luôn tự khớp chính sách mong muốn.

### 3.2. Một frame bị giật không phải luôn được bù đầy đủ

Giả sử máy bị kẹt trong lúc tải tài nguyên. `Time.deltaTime` có thể chịu giới hạn `maximumDeltaTime`, nên không nhất thiết bằng nguyên khoảng thời gian thực tế đã trôi qua. Việc giới hạn giúp tránh một bước mô phỏng khổng lồ sau khung hình dài, nhưng có nghĩa một timer dựa trên `deltaTime` được tích lũy không phải đồng hồ wall-clock tuyệt đối trong mọi trường hợp.

Nếu game cần kiểm tra **deadline theo thời gian thực của phiên chạy hiện tại**, hãy xem xét lấy một mốc từ `Time.realtimeSinceStartupAsDouble` và so thời điểm hiện tại với mốc đó (mục 9). Điều này **không** bảo đảm callback chạy khi ứng dụng đang bị treo hay không có frame; callback sẽ được quan sát khi runtime có cơ hội chạy tiếp.

## 4. Chuyển động bằng Transform trong Update

### 4.1. Đọc input và chuẩn hóa vận tốc chéo

Nếu đọc hai trục điều khiển, việc gộp input (1, 0, 1) trực tiếp cho vector độ dài √2 ≈ 1,414 khiến di chuyển chéo **nhanh hơn** di chuyển thẳng. Với joystick analog, có thể dùng `Vector3.ClampMagnitude(direction, 1f)` để giữ độ mạnh đầu vào nhỏ hơn 1 nhưng chặn đầu vào lớn hơn 1.

Tạo script **`FrameIndependentMover.cs`**:

~~~csharp
using UnityEngine;

public sealed class FrameIndependentMover : MonoBehaviour
{
    [SerializeField, Min(0f)] private float speed = 6f;

    private void Update()
    {
        // Ví dụ dùng Legacy Input Manager (Old hoặc Both).
        float horizontal = Input.GetAxisRaw("Horizontal");
        float vertical = Input.GetAxisRaw("Vertical");

        Vector3 input = new Vector3(horizontal, 0f, vertical);
        Vector3 direction = Vector3.ClampMagnitude(input, 1f);

        transform.position +=
            direction * speed * Time.deltaTime;
    }

    private void OnValidate()
    {
        if (float.IsNaN(speed) || float.IsInfinity(speed))
        {
            speed = 0f;
        }

        speed = Mathf.Max(0f, speed);
    }
}
~~~

Đoạn code làm ba việc riêng:

1. **Lấy input**: có thể đổi sang Unity Input System mới trong một adapter mà không thay công thức vận tốc.
2. **Giới hạn vector**: giữ tốc độ tối đa bằng `speed` khi đi chéo.
3. **Tính quãng đường theo giây**: `direction × speed × deltaTime`.

Ví dụ này di chuyển theo trục **world X/Z**, không theo hướng xoay của nhân vật. Nếu muốn di chuyển theo hướng nhân vật, chuyển vector local thành world qua `transform.TransformDirection(...)` hoặc dùng `transform.Translate(..., Space.Self)` tùy hợp đồng di chuyển. Khi có cha bị Scale/Rotation khác mặc định, cần cẩn thận với việc dùng `localPosition`.

**Chú ý về input:** `Input.GetAxisRaw` là API của **Legacy Input Manager**. Nếu dự án chỉ bật **Input System** mới, phải đọc `InputAction` tương ứng. Phần xử lý `direction × speed × deltaTime` vẫn giữ nguyên.

### 4.2. Tránh vượt quá điểm đích

Nếu di chuyển theo vị trí đích, không nên liên tục cộng bước rồi tự so sánh bằng dấu bằng với `Vector3`. Unity cung cấp `Vector3.MoveTowards` để không vượt quá vị trí đích:

~~~csharp
using UnityEngine;

public sealed class MoveToTarget : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField, Min(0f)] private float speed = 3f;

    private void Update()
    {
        if (target == null)
        {
            return;
        }

        float maxStep = speed * Time.deltaTime;
        transform.position = Vector3.MoveTowards(
            transform.position,
            target.position,
            maxStep);
    }
}
~~~

`maxStep` có đơn vị **đơn vị thế giới/frame**, được suy ra từ tốc độ đơn vị/giây và độ dài frame. Khi khoảng cách còn lại nhỏ hơn bước đi, `MoveTowards` đưa đối tượng tới đúng vị trí đích thay vì nhảy qua rồi dao động.

Đối với chuyển động quay có giới hạn góc theo giây, dùng `Quaternion.RotateTowards(current, target, degreesPerSecond * Time.deltaTime)`. `degreesPerSecond` có đơn vị **độ/giây**; không nhập trực tiếp “số độ mỗi frame”.

### 4.3. Lerp và bài toán làm mượt phụ thuộc FPS

Đoạn code sau thường được dùng để tạo chuyển động chậm dần:

~~~csharp
transform.position = Vector3.Lerp(
    transform.position, target.position,
    0.1f);
~~~

`0.1f` ở đây là **tỷ lệ mỗi lần gọi**, không phải tỷ lệ mỗi giây. Khi FPS tăng, mỗi giây có nhiều lần nội suy hơn nên tốc độ tiến gần mục tiêu cũng tăng. Cách dùng `Time.deltaTime` trực tiếp trong tham số `Lerp` có thể giảm vấn đề nhưng vẫn không biểu diễn chính xác cùng một hệ số giảm theo thời gian ở các bước có độ dài khác nhau.

Nếu muốn mô hình **giảm khoảng cách theo hàm mũ** với hệ số `lambda` tính bằng 1/giây, có thể dùng:

~~~csharp
float lambda = 5f; // Tốc độ hội tụ, đơn vị 1/giây.
float alpha = 1f - Mathf.Exp(-lambda * Time.deltaTime);

transform.position = Vector3.Lerp(
    transform.position, target.position, alpha);
~~~

Khi `lambda > 0` và `deltaTime >= 0`, `alpha` thuộc [0, 1] về mặt toán học. Hệ số này làm đáp ứng theo thời gian gần nhất quán giữa các bước cập nhật, giả định mục tiêu không thay đổi trong khoảng đang xét. **`Lerp` theo hàm mũ không có vận tốc cố định**: càng gần đích, quãng đường di chuyển mỗi giây càng nhỏ. Nếu cần **tốc độ di chuyển cố định**, dùng `MoveTowards`.

## 5. Update khác FixedUpdate ở đâu?

Unity có ít nhất hai nhịp quan trọng:

- `Update()` chạy theo **frame hiển thị**, tần suất biến động cùng FPS. Phù hợp đọc input, cập nhật UI, đếm thời gian gameplay và chuyển động không dùng bước vật lý.
- `FixedUpdate()` chạy theo **bước mô phỏng vật lý**. Trong một frame hiển thị có thể không có bước FixedUpdate hoặc có nhiều bước FixedUpdate, tùy thời gian tích lũy và cấu hình. Phù hợp xử lý `Rigidbody`.

Ví dụ `Time.fixedDeltaTime = 0.02f` tương ứng bước mô phỏng danh nghĩa **0,02 giây**, tức khoảng 50 bước/giây trong điều kiện thời gian mô phỏng được theo kịp. Không phải vì vậy mà màn hình sẽ vẽ đúng 50 FPS.

### 5.1. Rigidbody kinematic và bước cố định

Nếu GameObject dùng **Rigidbody 3D** và được cấu hình là **Is Kinematic**, có thể yêu cầu nó di chuyển qua `Rigidbody.MovePosition` trong `FixedUpdate`. Ví dụ **`KinematicMover.cs`**:

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
public sealed class KinematicMover : MonoBehaviour
{
    [SerializeField, Min(0f)] private float speed = 6f;

    private Rigidbody body;
    private Vector3 currentDirection;

    private void Awake()
    {
        body = GetComponent<Rigidbody>();
    }

    private void Update()
    {
        // Đọc input ở nhịp frame; không bỏ việc đọc theo renderer.
        Vector3 input = new Vector3(
            Input.GetAxisRaw("Horizontal"),
            0f,
            Input.GetAxisRaw("Vertical"));

        currentDirection = Vector3.ClampMagnitude(input, 1f);
    }

    private void FixedUpdate()
    {
        Vector3 displacement =
            currentDirection * speed * Time.fixedDeltaTime;

        body.MovePosition(body.position + displacement);
    }
}
~~~

Trong Inspector, bật **Is Kinematic** trên Rigidbody để dùng kiểu điều khiển minh họa. Có thể bật **Interpolation** nếu cần giảm cảm giác giật hình khi tốc độ render khác physics, rồi kiểm tra kết quả trên thiết bị thực.

**Không suy luận đoạn code trên là cách điều khiển mọi Rigidbody.** Rigidbody động chịu lực, trọng lực và va chạm; khi cần di chuyển theo lực hoặc vận tốc, thiết kế phải dùng API của Rigidbody phù hợp với mục tiêu vật lý. Liên tục gán `transform.position` cho Rigidbody động trong `Update` có thể làm kết quả collision/physics khó dự đoán.

### 5.2. Truyền sự kiện input sang FixedUpdate

Sự kiện nhấn nút trong Legacy Input, ví dụ `Input.GetKeyDown(KeyCode.Space)`, thường chỉ có hiệu lực trong một frame hiển thị. Nếu chỉ kiểm tra `GetKeyDown` trong `FixedUpdate`, bạn có thể bỏ lỡ sự kiện vì không phải frame nào cũng có physics step. Mô hình cơ bản là **ghi nhận trong `Update`, tiêu thụ trong `FixedUpdate`**:

~~~csharp
private bool jumpRequested;

private void Update()
{
    if (Input.GetKeyDown(KeyCode.Space))
    {
        jumpRequested = true;
    }
}

private void FixedUpdate()
{
    if (jumpRequested)
    {
        jumpRequested = false;
        // Thực hiện jump bằng API Rigidbody phù hợp.
    }
}
~~~

Đoạn code trên chỉ minh họa truyền **yêu cầu** giữa hai nhịp, không phải toàn bộ logic nhảy. Với nhiều sự kiện có thứ tự hoặc input cần buffer lâu hơn, dùng queue/state rõ ràng thay cho một `bool`. Khi dùng Input System mới, lựa chọn cách lấy input tùy chế độ Update của Input System; nguyên tắc tách input khỏi xử lý physics vẫn hữu ích.

## 6. Viết bộ đếm thời gian không phụ thuộc frame

Một timer 3 giây **không nên** viết như sau:

~~~csharp
private int framesLeft = 180;

private void Update()
{
    framesLeft--; // 180 frame KHÔNG cố định là 3 giây.
}
~~~

Thay vào đó, mỗi lần cập nhật trừ đi **số giây** đã trôi:

~~~csharp
remainingSeconds -= Time.deltaTime;
~~~

Tuy nhiên, một API timer thực tế còn cần xác định:

1. Timer bắt đầu khi nào? Bắt đầu ngay sau khởi tạo hay chỉ khi gọi `Start`?
2. Khi đến 0, có gửi sự kiện **một lần** hay lặp lại mỗi frame?
3. Có cho phép `deltaSeconds` âm, NaN, vô hạn?
4. Khi component bị tắt, timer dừng hay tiếp tục?
5. Khi pause, timer dùng scaled hay unscaled time?

### 6.1. Lớp C# thuần CountdownTimer

Tạo file **`CountdownTimer.cs`**. Class này **không cần kế thừa `MonoBehaviour`** và không gọi Unity API:

~~~csharp
using System;

public sealed class CountdownTimer
{
    private readonly float durationSeconds;

    public float RemainingSeconds { get; private set; }
    public bool IsRunning { get; private set; }

    public CountdownTimer(float durationSeconds)
    {
        if (float.IsNaN(durationSeconds) ||
            float.IsInfinity(durationSeconds) ||
            durationSeconds <= 0f)
        {
            throw new ArgumentOutOfRangeException(
                nameof(durationSeconds),
                "Thời lượng phải dương và hữu hạn.");
        }

        this.durationSeconds = durationSeconds;
        RemainingSeconds = durationSeconds;
    }

    public void Start()
    {
        RemainingSeconds = durationSeconds;
        IsRunning = true;
    }

    // Trả true đúng một lần khi thời gian vừa chạy hết.
    public bool Tick(float deltaSeconds)
    {
        if (float.IsNaN(deltaSeconds) ||
            float.IsInfinity(deltaSeconds) ||
            deltaSeconds < 0f)
        {
            throw new ArgumentOutOfRangeException(
                nameof(deltaSeconds),
                "Bước thời gian phải không âm và hữu hạn.");
        }

        if (!IsRunning)
        {
            return false;
        }

        RemainingSeconds =
            Math.Max(0f, RemainingSeconds - deltaSeconds);

        if (RemainingSeconds > 0f)
        {
            return false;
        }

        IsRunning = false;
        return true;
    }

    public void Stop()
    {
        // Dừng nhưng giữ số giây còn lại.
        IsRunning = false;
    }

    public void Reset()
    {
        RemainingSeconds = durationSeconds;
        IsRunning = false;
    }
}
~~~

**Hợp đồng:**

- Timer mới được tạo ở trạng thái **chưa chạy**, `RemainingSeconds = durationSeconds`.
- `Start()` **bắt đầu lại từ đầu**, không phải tiếp tục số giây còn lại.
- `Tick(delta)` trừ thời gian do bên gọi cung cấp, chặn xuống dưới 0 bằng `Math.Max`, và trả `true` đúng tại lần cập nhật vượt/ngang mốc 0.
- Những lần gọi `Tick` tiếp theo khi đã hoàn thành trả `false`; nhờ đó phía gọi có thể phát hiệu ứng kết thúc **một lần**.
- `Stop()` ngừng chạy nhưng giữ Remaining; bản mẫu không cung cấp `Resume()`. Nếu game cần tiếp tục, bổ sung một API có hợp đồng rõ ràng thay vì dùng `Start()` (vì Start reset).
- `Reset()` đưa về trạng thái chưa chạy và full duration.

Với timer xử lý theo số giây, tổng các `deltaSeconds` quan trọng hơn **số lần Tick**. Một timer 2 giây có thể nhận `Tick(0.5f)` bốn lần hoặc `Tick(0.25f)` tám lần; về ý nghĩa, cả hai đều hoàn thành sau 2 giây tích lũy.

### 6.2. MonoBehaviour adapter cho nguồn thời gian

Tạo **`CountdownBehaviour.cs`** và gắn vào GameObject đang active trong Scene:

~~~csharp
using UnityEngine;

public sealed class CountdownBehaviour : MonoBehaviour
{
    [SerializeField, Min(0.01f)]
    private float durationSeconds = 3f;

    [SerializeField]
    private bool useUnscaledTime;

    private CountdownTimer timer;

    public float RemainingSeconds =>
        timer != null ? timer.RemainingSeconds : 0f;

    private void Awake()
    {
        timer = new CountdownTimer(durationSeconds);
    }

    private void Start()
    {
        timer.Start();
    }

    private void Update()
    {
        if (timer == null)
        {
            return;
        }

        float deltaSeconds = useUnscaledTime
            ? Time.unscaledDeltaTime
            : Time.deltaTime;

        if (timer.Tick(deltaSeconds))
        {
            Debug.Log("Đếm ngược hoàn tất.", this);
        }
    }

    private void OnValidate()
    {
        if (float.IsNaN(durationSeconds) ||
            float.IsInfinity(durationSeconds))
        {
            durationSeconds = 3f;
        }

        durationSeconds = Mathf.Max(0.01f, durationSeconds);
    }
}
~~~

Ở đây `CountdownTimer` chỉ biết **số giây**, còn `CountdownBehaviour` quyết định cấp thời gian nào. Trong Inspector:

- **Use Unscaled Time = false**: timer chạy theo game time, bị pause khi `Time.timeScale = 0`.
- **Use Unscaled Time = true**: timer chạy theo unscaled time, có thể hoàn thành trong lúc game pause nếu component vẫn active và `Update` vẫn được gọi.

Vì `Start` chỉ tự chạy một lần cho mỗi instance khi đủ điều kiện, tắt rồi bật lại GameObject **không tự gọi lại `timer.Start()`**. Trong quãng inactive, `Update` không chạy nên timer này **không tích lũy thời gian**; bật lại, nó tiếp tục từ `RemainingSeconds` cũ nếu vẫn `IsRunning`. Nếu yêu cầu reset mỗi lần bật, cần thêm chính sách riêng ở `OnEnable`, đồng thời bảo đảm timer đã được tạo.

**Về UI:** nếu hiển thị countdown theo giây nguyên, có thể dùng `Mathf.CeilToInt(RemainingSeconds)` để tránh hiển thị 0 quá sớm khi còn 0,2 giây. Với UI Text/TextMeshPro, chỉ cập nhật hiển thị khi cần; đừng tạo chuỗi định dạng không cần thiết ở hàng nghìn timer mỗi frame.

## 7. Kiểm thử luật chuyển động và timer ở nhiều bước thời gian

Phần lớn lỗi FPS dependence có thể phát hiện mà không cần cố ép Unity Editor chạy đúng một FPS. Hãy tách công thức khỏi nguồn time, sau đó **cấp bước thời gian giả lập** trong unit test.

### 7.1. Hàm dịch chuyển thuần theo dữ liệu đầu vào

Tạo **`MotionMath.cs`**:

~~~csharp
using System;
using UnityEngine;

public static class MotionMath
{
    public static Vector3 Step(
        Vector3 position,
        Vector3 desiredDirection,
        float speed,
        float deltaSeconds)
    {
        if (float.IsNaN(speed) ||
            float.IsInfinity(speed) ||
            speed < 0f ||
            float.IsNaN(deltaSeconds) ||
            float.IsInfinity(deltaSeconds) ||
            deltaSeconds < 0f)
        {
            throw new ArgumentOutOfRangeException(
                nameof(deltaSeconds), "Speed hoặc delta không hợp lệ.");
        }

        Vector3 direction =
            Vector3.ClampMagnitude(desiredDirection, 1f);

        return position + direction * speed * deltaSeconds;
    }
}
~~~

Đây là **hàm kiểm thử được trong EditMode**, không truy cập `Time.deltaTime` hoặc GameObject. `desiredDirection` được giả định là vector đầu vào hữu hạn; trong sản phẩm có nguồn dữ liệu không đáng tin, nên xác thực thêm các thành phần của vector.

### 7.2. EditMode test: 30 FPS và 120 FPS cho cùng thời gian

Dùng Unity Test Framework và NUnit. Tạo **`MotionAndTimerTests.cs`** trong test assembly **EditMode**:

~~~csharp
using System;
using NUnit.Framework;
using UnityEngine;

public sealed class MotionAndTimerTests
{
    [Test]
    public void MovingForOneSecond_HasSameNominalDistance()
    {
        Vector3 at30Fps = Vector3.zero;
        Vector3 at120Fps = Vector3.zero;

        for (int i = 0; i < 30; i++)
        {
            at30Fps = MotionMath.Step(
                at30Fps, Vector3.forward, 6f, 1f / 30f);
        }

        for (int i = 0; i < 120; i++)
        {
            at120Fps = MotionMath.Step(
                at120Fps, Vector3.forward, 6f, 1f / 120f);
        }

        Assert.That(at30Fps.z,
            Is.EqualTo(6f).Within(0.0001f));
        Assert.That(at120Fps.z,
            Is.EqualTo(6f).Within(0.0001f));
        Assert.That(at30Fps.z,
            Is.EqualTo(at120Fps.z).Within(0.0001f));
    }

    [Test]
    public void DiagonalInput_IsLimitedToSpeedCap()
    {
        Vector3 position = MotionMath.Step(
            Vector3.zero,
            new Vector3(1f, 0f, 1f),
            6f,
            1f);

        Assert.That(position.magnitude,
            Is.EqualTo(6f).Within(0.0001f));
    }

    [Test]
    public void TimerCompletesOnlyOnce()
    {
        var timer = new CountdownTimer(2f);
        timer.Start();

        Assert.IsFalse(timer.Tick(0.5f));
        Assert.IsFalse(timer.Tick(0.75f));
        Assert.That(timer.RemainingSeconds,
            Is.EqualTo(0.75f).Within(0.0001f));

        Assert.IsTrue(timer.Tick(0.75f));
        Assert.IsFalse(timer.Tick(1f));
        Assert.IsFalse(timer.IsRunning);
        Assert.That(timer.RemainingSeconds,
            Is.EqualTo(0f).Within(0.0001f));
    }

    [Test]
    public void InvalidDelta_IsRejected()
    {
        var timer = new CountdownTimer(1f);
        timer.Start();

        Assert.Throws<ArgumentOutOfRangeException>(
            () => timer.Tick(-0.1f));
        Assert.Throws<ArgumentOutOfRangeException>(
            () => timer.Tick(float.NaN));
    }
}
~~~

Test 30 và 120 FPS sử dụng **30 hoặc 120 bước bằng nhau để mô phỏng đúng 1 giây**. Đây là kiểm tra mô hình tuyến tính theo thời gian, không chứng minh mọi hệ vật lý, AI, input hay animation sẽ có kết quả giống tuyệt đối trên mọi máy.

Nên thêm test khi quy tắc mở rộng: timer pause/resume, thời lượng rất ngắn, input thay đổi giữa các bước, thời gian frame đột biến và logic bị hủy trước khi kết thúc.

## 8. Timer với coroutine: khi nào nên dùng?

**Coroutine** có thể biểu diễn chuỗi việc cần chờ một điều kiện hoặc chờ vài giây mà không cần lưu biến trạng thái cho mọi bước. Ví dụ xuất hiện hiệu ứng rồi tắt sau 2 giây:

~~~csharp
using System.Collections;
using UnityEngine;

public sealed class TemporaryEffect : MonoBehaviour
{
    private IEnumerator Start()
    {
        yield return new WaitForSeconds(2f);
        Destroy(gameObject);
    }
}
~~~

Ở đây `WaitForSeconds(2f)` dùng **scaled game time**. Khi `Time.timeScale = 0`, nó không đạt mốc bằng thời gian scaled mới. Thời điểm coroutine tiếp tục **không chính xác tuyệt đối đến mili-giây**: việc chờ được tính theo scheduling của frame; Unity tiếp tục coroutine ở frame phù hợp sau khi thời gian chờ thỏa điều kiện.

### 8.1. Chờ theo thời gian không scale

Nếu muốn thông báo UI biến mất sau 2 giây **kể cả khi game pause**:

~~~csharp
using System.Collections;
using UnityEngine;

public sealed class PauseIndependentNotice : MonoBehaviour
{
    private IEnumerator Start()
    {
        yield return new WaitForSecondsRealtime(2f);
        Debug.Log("Thông báo đã hết hạn.", this);
    }
}
~~~

`WaitForSecondsRealtime` không chịu tác động của `timeScale`. Nhưng coroutine vẫn cần một đối tượng/runtime đủ điều kiện để chạy tiếp: nếu GameObject chứa coroutine bị vô hiệu hóa hoặc bị hủy, coroutine có thể bị dừng. **Đếm theo unscaled time không đồng nghĩa chạy ngầm bất kể vòng đời GameObject.**

### 8.2. Coroutine không phải thread

Coroutine do Unity điều phối qua các frame, **không tự chạy song song trên CPU** như một thread và không làm một đoạn tính toán nặng trở nên nhẹ hơn. Nếu vòng lặp trong coroutine thực hiện nhiều phép toán mà không `yield`, nó vẫn có thể làm đứng main thread.

Ngoài ra:

- `WaitForSeconds` chỉ phù hợp khi bạn cần **chờ**, không phải khi UI phải biết chính xác còn bao nhiêu giây ở mỗi frame.
- `yield return null` thường chờ sang frame tiếp theo, **không biểu diễn một khoảng thời gian cố định**.
- `WaitForFixedUpdate` chờ nhịp vật lý, **không có nghĩa** mỗi frame hiển thị chỉ có một fixed step.
- Coroutine cần chính sách dừng khi hủy hiệu ứng, đổi Scene hoặc trả object về pool. Khi GameObject bị set inactive, coroutine gắn với nó bị dừng; chỉ đặt `MonoBehaviour.enabled = false` không đồng nghĩa tự dừng mọi coroutine đang chạy.
- Không viết `while (true)` trong coroutine mà thiếu `yield` hoặc điều kiện thoát thích hợp.

Nếu game dùng `async/await` và `Task.Delay`, phải phân biệt loại thời gian được `Task.Delay` sử dụng với `Time.timeScale`; `Task.Delay` không tự hiểu game pause. Cần có chiến lược hủy (ví dụ `CancellationToken`), điều phối trở lại main thread trước khi truy cập Unity API và tránh truy cập GameObject đã bị hủy sau một `await`.

## 9. Bộ đếm theo deadline thời gian thực

Timer tích lũy `deltaTime` rất phù hợp với **gameplay time**, nhưng một số tác vụ cần theo **thời gian thực kể từ lúc bắt đầu**. Ví dụ: cửa sổ thông báo mạng hoặc màn hình xác nhận cần hết hạn sau 10 giây trong phiên ứng dụng, không phụ thuộc `Time.timeScale`.

Thay vì trừ từng `deltaTime`, lưu **deadline**:

~~~text
deadline = now + duration
remaining = max(0, deadline - now)
expired = now >= deadline
~~~

Ví dụ file **`RealTimeDeadline.cs`**:

~~~csharp
using System;
using UnityEngine;

public sealed class RealTimeDeadline : MonoBehaviour
{
    [SerializeField, Min(0.01f)]
    private float durationSeconds = 10f;

    private double deadline;
    private bool waiting;

    [ContextMenu("Begin real-time deadline")]
    public void Begin()
    {
        if (float.IsNaN(durationSeconds) ||
            float.IsInfinity(durationSeconds) ||
            durationSeconds <= 0f)
        {
            Debug.LogError("Duration không hợp lệ.", this);
            return;
        }

        deadline =
            Time.realtimeSinceStartupAsDouble + durationSeconds;
        waiting = true;
    }

    private void Update()
    {
        if (!waiting)
        {
            return;
        }

        double now = Time.realtimeSinceStartupAsDouble;
        double remaining = Math.Max(0.0, deadline - now);

        if (remaining <= 0.0)
        {
            waiting = false; // Đảm bảo callback chỉ một lần.
            Debug.Log("Hết hạn theo thời gian thực.", this);
        }
    }
}
~~~

Trong ví dụ này, `now` là thời gian runtime không scale; thay `Time.timeScale` không làm deadline chạy chậm hơn. Nếu GameObject bị inactive một lúc rồi active lại **trước khi instance bị hủy**, `Update` sẽ nhìn thấy deadline đã qua và báo hết hạn ở frame đầu tiên có thể chạy, chứ không “chạy callback trong lúc inactive”.

**Hạn chế cần hiểu:**

- Mốc `realtimeSinceStartupAsDouble` phù hợp **trong phiên chạy hiện tại**; không lưu nguyên mốc đó làm thời hạn có ý nghĩa qua lần tắt/mở ứng dụng.
- Nếu cần thời hạn xuyên nhiều phiên (ví dụ phần thưởng hàng ngày), cần mô hình thời gian lưu bền vững, kiểm soát clock của thiết bị hoặc nguồn server tùy mức tin cậy; không suy diễn từ `Time.realtimeSinceStartupAsDouble`.
- Deadline được **kiểm tra** trong `Update` nên sự kiện thực thi vào frame tiếp theo sau khi đủ hạn; không phải bộ hẹn giờ ngắt có độ chính xác tuyệt đối.
- Nếu muốn countdown gameplay **đóng băng khi pause**, chọn scaled timer thay vì deadline unscaled.

## 10. Tăng tốc, va chạm và tính nhất quán mô phỏng

“Nhân `deltaTime`” giải quyết vấn đề **đơn vị vận tốc**, nhưng không bảo đảm mọi hệ tích phân cho kết quả giống nhau giữa những bước thời gian khác nhau.

Ví dụ vật thể chịu gia tốc không đổi:

~~~text
velocity = velocity + acceleration × deltaTime
position = position + velocity × deltaTime
~~~

Đây là một dạng **tích phân rời rạc**. Nếu bạn thực hiện 30 bước hay 120 bước cho cùng 1 giây, vị trí tính được **có thể khác nhau** vì sai số xấp xỉ phụ thuộc kích thước bước, dù gia tốc và tổng thời gian giống nhau.

Giả sử vật thể bắt đầu đứng yên với gia tốc 10 đơn vị/giây² trong 1 giây. Kết quả chuyển động liên tục lý tưởng là quãng đường:

\[
s = \tfrac12 a t^2 = \tfrac12 \times 10 \times 1^2 = 5
\]

Nếu cập nhật `velocity` trước rồi cập nhật `position` như công thức rời rạc trên, với bước đều `Δt = 1/N`, quãng đường trở thành:

\[
s_N = 5\,(1+1/N)
\]

| Số bước trong 1 giây | Kết quả tích phân ví dụ | Sai lệch so với 5 |
| ---: | ---: | ---: |
| 30 | ≈ 5,1667 | ≈ +0,1667 |
| 60 | ≈ 5,0833 | ≈ +0,0833 |
| 120 | ≈ 5,0417 | ≈ +0,0417 |

Vì vậy:

- Với chuyển động đơn giản có tốc độ cố định, `position += velocity * dt` thường đủ rõ và đúng về thời gian.
- Với vật lý, va chạm hoặc hệ mô phỏng cần bước nhất quán, hãy dùng **bước cố định**, API vật lý và cơ chế tương ứng. Một fixed timestep giúp kiểm soát bước tích phân nhưng **không tự đảm bảo tính xác định tuyệt đối** trên mọi nền tảng.
- Với game multiplayer, replay hoặc mô phỏng deterministic, cần kiến trúc đồng bộ input, mô phỏng và xử lý số học/va chạm riêng; chỉ nhân `deltaTime` không đủ.

Tốc độ khung hình cũng ảnh hưởng tới **tần suất lấy mẫu input**, **thời điểm nhận va chạm**, **frame có thể chạy sự kiện timeout** và **mức mượt hình ảnh**. Mục tiêu của thiết kế độc lập FPS là giữ **ý nghĩa theo thời gian** ổn định và xác định rõ phần sai số chấp nhận được.

## 11. Chọn cơ chế theo nhiệm vụ

| Nhiệm vụ | Cơ chế gợi ý | Lý do |
| --- | --- | --- |
| Nhân vật không dùng Rigidbody di chuyển 6 đơn vị/giây | `Update` + `speed * Time.deltaTime` | Vận tốc có đơn vị theo giây, bám frame hình ảnh. |
| Rigidbody kinematic di chuyển theo nhịp vật lý | Đọc input ở `Update`, `MovePosition` trong `FixedUpdate` với `fixedDeltaTime` | Tách nhịp lấy mẫu input và bước vật lý. |
| Cooldown kỹ năng dừng khi game pause | `CountdownTimer.Tick(Time.deltaTime)` | Thời gian gameplay đã scale. |
| Thông báo UI phải hết hạn dù pause | `Tick(Time.unscaledDeltaTime)` hoặc `WaitForSecondsRealtime` | Không chịu `timeScale`, miễn component còn hoạt động. |
| Hiệu ứng chờ 2 giây rồi hủy | Coroutine + `WaitForSeconds(2f)` | Cú pháp ngắn, chờ theo game time, không cần hiển thị số giây còn lại. |
| Hạn theo thời gian thực của phiên app | `realtimeSinceStartupAsDouble` + deadline | Không cần tích lũy từng delta và không chịu `timeScale`. |
| Đếm đòn, lượt, sự kiện theo vòng | Biến đếm **sự kiện/lượt**, không dùng thời gian | Không phải mọi “counter” đều là timer. |
| Animation và âm thanh đồng bộ gameplay | Dùng nguồn thời gian và cập nhật thích hợp theo subsystem | Tránh giả định animator/audio luôn dùng cùng timeScale như script. |

### Cân nhắc khi kết hợp với Scene, prefab và pooling

- **Prefab** có thể chứa component timer; mỗi instance phải có **trạng thái countdown riêng**, không lưu RemainingSeconds lên `ScriptableObject` cấu hình dùng chung.
- **Đổi Scene/unload** có thể hủy GameObject chứa coroutine hoặc timer. Nếu timer phải sống xuyên Scene, quản lý nó ở service có vòng đời phù hợp thay vì ép mọi GameObject thành persistent.
- **Object pooling** không tạo lại component mỗi lần lấy từ pool; cần xác định khi nào gọi `Reset`/`Start` và dọn coroutine/event subscription từ lượt sử dụng trước.
- **Đối tượng inactive** thường không nhận `Update`; đồng hồ scaled/unscaled dựa trên Tick sẽ tạm dừng nếu không có nơi khác gọi Tick. Deadline lưu mốc thực có thể cho kết quả “đã quá hạn” ngay khi được kích hoạt lại.
- **Tải tài nguyên bất đồng bộ** có thể gây frame dài; nên đo bằng Unity Profiler, đặc biệt khi CPU/GC/frame time trên thiết bị đích thay đổi lớn.

## 12. Bài thực hành: di chuyển và đếm ngược ở nhiều FPS

### Chuẩn bị

1. Tạo một Scene 3D thử nghiệm, thêm **Plane** và một **Cube** tên `FrameMover` tại `Position = (0, 0.5, 0)`.
2. Gắn `FrameIndependentMover` lên Cube, đặt `speed = 6`.
3. Tạo một Empty GameObject tên `TimerLab`, gắn `CountdownBehaviour`, đặt `durationSeconds = 3`.
4. Tạo thêm Empty GameObject tên `PauseLab` và dùng script `PauseToggleDemo` bên dưới để chuyển `Time.timeScale` giữa 1 và 0.
5. Dự án dùng Legacy Input Manager (Old/Both) cho ví dụ bàn phím; nếu dự án chỉ bật Input System mới, thay phần đọc phím tương ứng.

Tạo file **`PauseToggleDemo.cs`**:

~~~csharp
using UnityEngine;

public sealed class PauseToggleDemo : MonoBehaviour
{
    private void Update()
    {
        if (Input.GetKeyDown(KeyCode.P))
        {
            Time.timeScale = Time.timeScale > 0f ? 0f : 1f;
            Debug.Log($"timeScale = {Time.timeScale}", this);
        }
    }

    private void OnDisable()
    {
        // Dọn trạng thái demo để không vô tình giữ pause trong Editor.
        Time.timeScale = 1f;
    }
}
~~~

Đây chỉ là **công cụ thử nghiệm**. Trong trò chơi thật, quản lý pause tập trung để tránh nhiều script tự sửa `Time.timeScale` và ghi đè nhau. Nếu người dùng thoát Play Mode khi game đang pause, luôn kiểm tra trạng thái timeScale khi trở lại.

### Các bước thực hiện

1. **Thử frame-dependent sai:** gắn script `WrongMovement` lên một Cube thử nghiệm riêng, so với `FrameIndependentMover`. Quan sát sự khác biệt khi mức FPS thay đổi. Không để hai script cùng điều khiển một Transform trong phép thử.
2. **Di chuyển theo giây:** đưa `FrameMover` về vị trí ban đầu, vào Play Mode, giữ **W** khoảng 1 giây theo đồng hồ. Với speed = 6 và `Time.timeScale = 1`, vị trí Z tăng xấp xỉ 6 đơn vị nếu giữ input liên tục đủ 1 giây; sai lệch thực tế do độ trễ thao tác, frame và giới hạn FPS.
3. **Đối chiếu FPS:** thử ở các cấu hình mục tiêu như 30 và 60 FPS bằng cách cấu hình giới hạn frame trong project/build hoặc công cụ profiling phù hợp. Không giả định `Application.targetFrameRate` luôn đạt đúng FPS mong muốn (VSync và hiệu năng có thể chi phối).
4. **Thử đường chéo:** giữ **W + D** để quan sát tốc độ tối đa không lớn hơn speed được cấu hình nhờ `ClampMagnitude`.
5. **Timer scaled:** đặt `useUnscaledTime = false`, vào Play Mode và bấm **P** khi countdown đang chạy. Xác nhận trong lúc pause timer không giảm theo `deltaTime`; bấm P lần nữa để tiếp tục, rồi chờ thông báo kết thúc.
6. **Timer unscaled:** dừng Play Mode để khởi động lại từ đầu, bật `useUnscaledTime = true`, vào Play Mode, bấm P khi timer đang chạy. Timer vẫn tiếp tục và có thể kết thúc sau khoảng 3 giây thời gian thực dù game pause.
7. **Chạy unit test:** chạy `MotionAndTimerTests` trong Unity Test Runner; so sánh kết quả 30 và 120 bước, timer hoàn thành một lần, input chéo và đầu vào `deltaSeconds` không hợp lệ.
8. **Thử tắt GameObject:** khi countdown đang chạy, tắt GameObject `TimerLab` rồi bật lại. Giải thích vì sao timer dùng Tick trong `Update` không tự trừ thời gian trong thời gian object inactive, kể cả khi chọn unscaled.
9. **Thử deadline:** gắn `RealTimeDeadline` lên một GameObject còn active, chạy `Begin` trong Play Mode, thay đổi `timeScale` và so kết quả với timer scaled.

### Tự đối chiếu

| Phép thử | Kết quả mong đợi | Giải thích |
| --- | --- | --- |
| `WrongMovement` với bước 0,1/frame | 30 FPS khoảng 3 đơn vị/giây, 120 FPS khoảng 12 | Sai vì quãng đường cố định mỗi frame. |
| `FrameIndependentMover` speed 6 | Gần 6 đơn vị/giây ở 30/60/120 FPS | Quãng đường mỗi frame là `speed * deltaTime`. |
| `W + D` so với `W` | Không nhanh hơn √2 lần | `Vector3.ClampMagnitude` giới hạn độ dài vector input. |
| Timer 3 giây, scaled và `timeScale = 0` | Timer ngừng giảm cho tới khi tiếp tục | `Time.deltaTime` theo thời gian game. |
| Timer 3 giây, unscaled và `timeScale = 0` | Tiếp tục giảm khi component active | `Time.unscaledDeltaTime` không bị scale. |
| Countdown timer nhận tổng 2 giây qua Tick | Hoàn thành và trả `true` đúng một lần | Timer theo tổng thời gian, không theo số frame. |
| Component countdown inactive rồi active | Giữ số giây còn lại trong quãng không Tick | Code không cập nhật state khi inactive. |
| Deadline unscaled trong cùng phiên chạy | Kiểm tra hết hạn theo `realtimeSinceStartupAsDouble` | Mốc thời gian thực thay vì tích lũy delta frame. |

### Câu hỏi tự kiểm tra

1. **Vì sao tốc độ 0,1 đơn vị/frame thay đổi theo FPS?** Vì số lần cộng 0,1 mỗi giây thay đổi theo số frame.
2. **Để nhân vật đi 6 đơn vị/giây, mỗi frame nên cộng bao nhiêu?** `direction * 6f * Time.deltaTime` với direction phù hợp; không phải 6 đơn vị mỗi frame.
3. **Có nên đưa input `GetKeyDown` chỉ vào `FixedUpdate`?** Không nên trong cách sử dụng Legacy Input thông thường; đọc sự kiện ở `Update` và chuyển yêu cầu sang bước physics.
4. **`WaitForSeconds(3f)` có đảm bảo callback đúng thời điểm 3,000 giây không?** Không; coroutine được tiếp tục theo scheduler và frame, còn thời gian chờ bị ảnh hưởng bởi `timeScale`.
5. **`WaitForSecondsRealtime` có tiếp tục khi GameObject bị hủy không?** Không; coroutine phụ thuộc vòng đời host, không chạy độc lập như dịch vụ nền.
6. **Nếu pause bằng `timeScale = 0`, timer dùng `unscaledDeltaTime` có chạy không?** Có, khi component vẫn active và nhận `Update`.
7. **Nhân `deltaTime` đã bảo đảm mô phỏng gia tốc/va chạm deterministic chưa?** Chưa; tích phân rời rạc, lấy mẫu input và physics có thể tạo khác biệt.
8. **Bộ đếm cần đúng mốc thời gian thực sau frame giật dài nên dựa trên gì?** Có thể dùng một deadline dựa vào `Time.realtimeSinceStartupAsDouble`, lưu ý callback chỉ chạy khi runtime có frame để xử lý.

## 13. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Nhân vật chạy nhanh hơn trên thiết bị FPS cao | Cộng vị trí/rotation theo lượng cố định mỗi frame | Dùng tốc độ theo giây nhân `deltaTime` hoặc `fixedDeltaTime` đúng vòng cập nhật. |
| Đi chéo nhanh hơn đi thẳng | Cộng hai trục input khiến vector dài √2 | `Vector3.ClampMagnitude(input, 1f)` hoặc normalize khi thích hợp. |
| Timer 180 frame lúc nhanh lúc chậm | Dùng frame count như giây | Lưu thời lượng bằng giây và trừ `deltaSeconds`. |
| Timer kết thúc liên tục ở mọi frame sau khi về 0 | Không tắt trạng thái chạy/không có cạnh chuyển trạng thái | Đảm bảo complete một lần, ví dụ `Tick()` trả `true` ở thời điểm vừa hết hạn. |
| Timer chạy trong pause khi không mong muốn | Dùng `unscaledDeltaTime` cho gameplay timer | Chuyển sang scaled `Time.deltaTime` nếu yêu cầu dừng khi pause. |
| UI countdown đứng yên trong pause | UI đang dùng `Time.deltaTime` | Dùng `unscaledDeltaTime` hoặc deadline unscaled nếu UI cần tiếp tục. |
| Physics giật hoặc va chạm bất thường | Gán Transform trực tiếp cho Rigidbody động ở `Update` | Thiết kế chuyển động bằng Rigidbody ở `FixedUpdate`; kiểm tra interpolation. |
| Bỏ lỡ phím nhảy | Lấy `GetKeyDown` trong `FixedUpdate` | Đọc ở `Update`, buffer yêu cầu cho bước physics. |
| Coroutine chờ 3 giây nhưng báo muộn một frame | Scheduler tiếp tục ở frame sau ngưỡng | Chấp nhận độ trễ frame hoặc kiểm tra deadline theo yêu cầu. |
| Timer bỗng tạm dừng khi GameObject inactive | Không nhận `Update`/coroutine có thể bị dừng | Định nghĩa owner/lifecycle phù hợp hoặc dùng service độc lập khi cần. |
| Đổi FPS mà chuyển động gia tốc vẫn khác | Sai số tích phân theo kích thước bước | Dùng fixed timestep/physics hoặc tích phân phù hợp; test dung sai và hành vi. |
| Giá trị điều khiển nhảy tới vị trí xa sau hitch | Delta bước lớn hoặc logic bù frame không kiểm soát | Hiểu `maximumDeltaTime`, xem xét clamp/chính sách xử lý frame dài và đo bằng Profiler. |
| Timer thực bị lệch do đồng hồ hệ thống chỉnh lại | Dùng `DateTime.Now` làm nguồn thời gian trò chơi trong phiên | Dùng clock runtime monotonic phù hợp; khi xuyên phiên phải có chính sách lưu/nguồn tin cậy. |

## 14. Gắn với phát hành và đo hiệu năng

Chuyển động tính đúng theo giây chỉ là bước đầu để trò chơi ổn định trên thiết bị. Khi kiểm tra bản build:

- Dùng **Unity Profiler** để xem **CPU frame time**, số lần `Update`/`FixedUpdate` và nguồn cấp phát `GC Alloc` nếu có.
- So sánh trên máy có mức FPS khác nhau: 30/60/120 không chỉ là cấu hình mục tiêu, mà phải **đo FPS thực tế**. Khi VSync hoặc tải CPU giới hạn, target FPS có thể không đạt.
- Khi tạo nhiều GameObject từ prefab, tránh cấp phát chuỗi, mảng hoặc component mới không cần thiết mỗi frame trong timer/movement. Nếu object pooling, định nghĩa rõ cách reset state bộ đếm.
- Với physics, xem xét **fixed timestep**, interpolation, độ ổn định va chạm và chi phí CPU khi số bước vật lý tăng sau frame giật.
- Với animation và audio, kiểm tra clock/tốc độ phát riêng của từng subsystem. Đổi `Time.timeScale` không nên được xem là cam kết mọi âm thanh/hiệu ứng tự dừng theo cùng cách.
- Với scene loading bất đồng bộ, chú ý frame dài và sự kiện timer có thể được quan sát trễ. Nếu kết quả phụ thuộc mốc thực, dùng deadline rõ ràng thay vì giả định timer chạy đúng một lần mỗi phần nhỏ cố định.

**Tiêu chí thành công:** ở các thiết bị khác nhau, nhân vật đi gần cùng quãng đường sau cùng thời gian gameplay, cooldown diễn ra theo chính sách scaled/unscaled đã chọn, không bỏ input quan trọng, và các trường hợp pause, frame giật hoặc unload Scene có hành vi được xác định trước.

## Ghi nhớ

**Tốc độ phải có đơn vị theo giây, không phải theo frame.** Trong `Update`, dùng `speed * Time.deltaTime` cho chuyển động theo gameplay time; trong xử lý Rigidbody, phối hợp input ở `Update` với bước vật lý `FixedUpdate` và `Time.fixedDeltaTime` khi phù hợp. Bộ đếm nên nhận **deltaSeconds**, giữ state riêng và hoàn thành **một lần**; adapter quyết định dùng `deltaTime` hay `unscaledDeltaTime`. `WaitForSeconds` là chờ scaled, `WaitForSecondsRealtime` là chờ unscaled, còn deadline dựa trên `realtimeSinceStartupAsDouble` phù hợp cho mốc thời gian thực trong phiên chạy. **Độc lập FPS không đồng nghĩa hoàn toàn deterministic**: hãy kiểm thử ở nhiều bước thời gian, kiểm tra vòng đời GameObject và đo trên thiết bị đích.
