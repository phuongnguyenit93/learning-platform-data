# Sử dụng deltaTime, fixedDeltaTime và thời gian không chịu timeScale

Trong Unity, số khung hình được vẽ mỗi giây không cố định. Một thiết bị có thể hiển thị 30 FPS, máy khác đạt 120 FPS; khung hình còn có thể chậm đi khi tải Scene, phát hiệu ứng, xử lý vật lý hoặc thu gom bộ nhớ. Nếu bạn di chuyển nhân vật “mỗi frame tiến 0,1 đơn vị” thì tốc độ chơi sẽ phụ thuộc phần cứng. Ngược lại, hiệu ứng **Pause** hoặc **Slow Motion** đòi hỏi một số hệ thống chậm/dừng theo game, trong khi menu tạm dừng và đồng hồ thực vẫn chạy.

Bài thuộc chương **Thời gian và bất đồng bộ** của **GAME_UNITY**, trong bối cảnh phát triển và phát hành trò chơi bằng Unity: tổ chức Scene, GameObject và Prefab, viết hành vi C# trên `MonoBehaviour`, kết hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và kiểm tra hiệu năng trên thiết bị đích. Trọng tâm là sử dụng chính xác **`Time.deltaTime`**, **`Time.fixedDeltaTime`** và **thời gian không chịu `Time.timeScale`** để các hệ thống hoạt động theo đúng “đồng hồ” của mình.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **khung hình render** với **bước cập nhật vật lý cố định** và hiểu tại sao `Update`, `FixedUpdate` có nhịp gọi khác nhau.
- Sử dụng `Time.deltaTime` để tích lũy thời gian, tính dịch chuyển/tốc độ theo giây trong `Update`.
- Sử dụng `Time.fixedDeltaTime` đúng chỗ khi mô phỏng từng bước cố định; biết khi nào không cần tự nhân thêm thời gian, ví dụ một số lệnh lực của Rigidbody.
- Giải thích tác động của `Time.timeScale` tới `Time.deltaTime`, vật lý, coroutine và các timer sử dụng thời gian game.
- Chọn `Time.unscaledDeltaTime`, `Time.unscaledTime`, `Time.realtimeSinceStartup` hoặc `WaitForSecondsRealtime` khi một tính năng phải tiếp tục chạy trong Pause.
- Tạo demo Unity so sánh GameObject di chuyển trong `Update` và Rigidbody di chuyển trong `FixedUpdate`, kết hợp HUD Pause/Slow Motion.
- Nhận diện sai sót như di chuyển theo số frame, dùng `fixedDeltaTime` trong `Update`, gọi vật lý ở sai callback, hoặc trộn đồng hồ game với đồng hồ thực.

## 2. Hai nhịp quan trọng: frame và bước vật lý

Unity tổ chức các callback dựa trên hai nhịp khác nhau:

1. **`Update()`**: thường chạy **một lần cho mỗi khung hình render** trên một `MonoBehaviour` đủ điều kiện hoạt động. Khoảng cách giữa hai lần gọi thay đổi theo tải máy và tốc độ render.
2. **`FixedUpdate()`**: chạy theo **lịch bước mô phỏng cố định** của Unity. Trong một khung hình render có thể có **0, 1 hoặc nhiều lần** `FixedUpdate` để bắt kịp thời gian mô phỏng.

Ví dụ giả định cấu hình bước vật lý là **0,02 giây thời gian game** (50 bước mỗi giây thời gian game):

| Tình huống render | `Update` trong 1 giây thực, xấp xỉ | `FixedUpdate` trong 1 giây thực, xấp xỉ khi `timeScale = 1` |
| --- | ---: | ---: |
| Render 30 FPS | 30 lần | 50 lần, phân bổ không đều giữa các frame |
| Render 60 FPS | 60 lần | 50 lần, có frame không có bước vật lý |
| Render 120 FPS | 120 lần | 50 lần, nhiều frame không có bước vật lý |

Các số trên là **mô hình lý tưởng**, không phải cam kết về số lần thực tế. Khi ứng dụng quá tải, Unity có giới hạn thời gian bù mô phỏng; việc thay đổi `timeScale` hoặc `fixedDeltaTime` cũng làm nhịp vật lý thay đổi.

```mermaid
flowchart TD
    A["Vòng lặp Unity"]
    A --> B["Thời gian game đã tích lũy"]
    B --> C{"Đã đến bước fixed tiếp theo?"}
    C -->|"Có"| D["FixedUpdate + bước mô phỏng vật lý"]
    D --> C
    C -->|"Chưa"| E["Update trong khung hình hiện tại"]
    E --> F["LateUpdate và các bước render"]
    F --> A
```

Sơ đồ chỉ giúp hình dung sự khác biệt về **nhịp**; vòng đời thực tế có nhiều giai đoạn khác, và không nên dùng sơ đồ làm quy tắc cho mọi thứ tự callback giữa các GameObject.

### 2.1. Tại sao không “mỗi frame cộng cùng một lượng”?

Đoạn mã:

```csharp
private void Update()
{
    transform.position += Vector3.right * 0.1f;
}
```

di chuyển **0,1 đơn vị cho mỗi frame**:

- 30 FPS → khoảng **3 đơn vị/giây**.
- 60 FPS → khoảng **6 đơn vị/giây**.
- 120 FPS → khoảng **12 đơn vị/giây**.

Nếu thiết kế yêu cầu **3 đơn vị/giây**, phép tính phải dùng **thời gian đã trôi qua**, không chỉ số lần `Update` được gọi.

## 3. `Time.deltaTime` — khoảng thời gian game giữa các frame

Trong `Update`, `Time.deltaTime` biểu thị khoảng **thời gian game đã trôi qua từ khung hình trước**, tính bằng **giây**. Nó chịu ảnh hưởng của `Time.timeScale`, đồng thời chịu những quy tắc giới hạn bước thời gian của Unity khi frame kéo dài bất thường.

### 3.1. Công thức cơ bản

Nếu một đối tượng cần đi với vận tốc không đổi `v` đơn vị/giây, thì dịch chuyển trong một bước là:

\[
\Delta x = v \times \Delta t
\]

với `Δt` là khoảng thời gian tương ứng. Trong Unity:

```csharp
using UnityEngine;

public sealed class FrameMover : MonoBehaviour
{
    [SerializeField, Min(0f)] private float speed = 3f;

    private void Update()
    {
        transform.position += Vector3.right * (speed * Time.deltaTime);
    }
}
```

Ở đây `speed` có **đơn vị/giây**; `Time.deltaTime` có **giây**; tích của chúng là **đơn vị**. Bạn không phải chỉnh speed theo FPS.

Với `speed = 3`:

- Ở 60 FPS và `timeScale = 1`, một frame khoảng `1/60` giây → khoảng `0,05` đơn vị/frame.
- Ở 30 FPS, một frame khoảng `1/30` giây → khoảng `0,10` đơn vị/frame.
- Sau khoảng một giây game, tổng dịch chuyển lý tưởng đều gần **3 đơn vị**.

Chính xác tới mức nào còn phụ thuộc việc tích phân chuyển động, frame spike, thay đổi tốc độ, va chạm và những giới hạn thời gian của Unity. **`deltaTime` giúp tốc độ ít phụ thuộc FPS, không đảm bảo mô phỏng phức tạp sẽ cho kết quả giống hệt ở mọi FPS.**

### 3.2. Tích lũy timer bằng `deltaTime`

Một bộ đếm thời gian chịu tốc độ game:

```csharp
using UnityEngine;

public sealed class GameplayCountdown : MonoBehaviour
{
    [SerializeField, Min(0f)] private float duration = 5f;
    private float remaining;

    private void OnEnable()
    {
        remaining = duration;
    }

    private void Update()
    {
        if (remaining <= 0f)
        {
            return;
        }

        remaining = Mathf.Max(0f, remaining - Time.deltaTime);

        if (remaining == 0f)
        {
            Debug.Log("Bộ đếm thời gian game kết thúc.", this);
        }
    }
}
```

Bộ đếm này dừng tiến khi `timeScale = 0` và chậm đi khi `timeScale = 0.5`. Đó là lựa chọn hợp lý cho **thời gian buff, cooldown theo gameplay, đồng hồ trận đấu** nếu thiết kế yêu cầu chúng bị ảnh hưởng bởi Slow Motion/Pause.

Việc kiểm tra `remaining == 0f` trong ví dụ an toàn vì trước đó có `Mathf.Max(0f, ...)`, đảm bảo giá trị được gán đúng bằng 0 khi hết hạn. Nếu tự cộng/trừ số thực mà không chặn biên, không nên so sánh số thực bằng nhau một cách máy móc.

### 3.3. `Time.deltaTime` trong `FixedUpdate`

Trong callback `FixedUpdate`, Unity cung cấp `Time.deltaTime` tương ứng bước fixed hiện hành; tuy nhiên, để mã dễ đọc và thể hiện chủ ý, bài thực hành sẽ dùng **`Time.fixedDeltaTime`** khi tính dịch chuyển trong `FixedUpdate`.

Không viết code dựa vào giả định `Time.deltaTime` **luôn** là khoảng giữa hai frame render ở **mọi** callback. Nghĩa của nó phụ thuộc nơi được truy cập.

## 4. `Time.fixedDeltaTime` — độ dài bước vật lý cố định

**`Time.fixedDeltaTime`** là khoảng thời gian mô phỏng cố định (tính bằng **giây thời gian game**) mà Unity dùng để xác định nhịp cập nhật vật lý. Trong nhiều dự án, giá trị mặc định thường là **0,02 giây**, nhưng nó có thể được thay đổi ở **Project Settings > Time** hoặc bằng mã.

```csharp
private void FixedUpdate()
{
    // Mỗi lần được gọi, tính dịch chuyển theo một bước fixed.
    float distance = 2f * Time.fixedDeltaTime;
}
```

Nếu `fixedDeltaTime = 0.02`, vận tốc **2 đơn vị/giây thời gian game** tương ứng **0,04 đơn vị** trên một bước fixed.

### 4.1. Rigidbody và `FixedUpdate`

Với đối tượng do hệ thống vật lý điều khiển, hãy thực hiện các thao tác vật lý phù hợp trong `FixedUpdate`. Ví dụ dùng Rigidbody **kinematic** và `MovePosition`:

```csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
public sealed class FixedStepMover : MonoBehaviour
{
    [SerializeField, Min(0f)] private float speed = 2f;
    private Rigidbody body;

    private void Awake()
    {
        body = GetComponent<Rigidbody>();

        if (!body.isKinematic)
        {
            Debug.LogWarning(
                "Hãy bật Is Kinematic cho demo MovePosition.", this);
        }
    }

    private void FixedUpdate()
    {
        Vector3 step = Vector3.forward * (speed * Time.fixedDeltaTime);
        body.MovePosition(body.position + step);
    }
}
```

Trong Inspector, đặt **Rigidbody > Is Kinematic = true** cho đối tượng dùng script này. Đây là ví dụ minh họa một đối tượng kinematic di chuyển với tốc độ theo giây bằng bước mô phỏng; với **Rigidbody động**, bạn cần chọn mô hình lực/vận tốc và API phù hợp.

**Không nhân `fixedDeltaTime` vô điều kiện vào mọi lời gọi Rigidbody.** Ví dụ `Rigidbody.AddForce(force, ForceMode.Force)` hoặc `ForceMode.Acceleration` biểu diễn lực/gia tốc mà hệ thống vật lý tích phân theo bước mô phỏng. Thông thường bạn truyền giá trị lực/gia tốc theo đơn vị phù hợp, **không tự nhân thêm `fixedDeltaTime`** trừ khi công thức cụ thể đòi hỏi.

### 4.2. Vì sao không dùng `fixedDeltaTime` để di chuyển trong `Update`?

Giả sử bạn viết:

```csharp
private void Update()
{
    transform.position += Vector3.right * (3f * Time.fixedDeltaTime);
}
```

Mỗi lần `Update` dịch chuyển cùng một lượng, nhưng **số lần Update phụ thuộc FPS**. Như vậy vẫn mắc lỗi phụ thuộc frame rate. Nếu cần logic theo frame render, dùng `Time.deltaTime` trong `Update`.

Ngược lại, dùng `Time.deltaTime` trong `FixedUpdate` không tự làm tốc độ phụ thuộc FPS theo cách nhiều người tưởng, vì Unity cung cấp giá trị fixed trong ngữ cảnh fixed. Tuy nhiên, chọn `Time.fixedDeltaTime` thể hiện đúng ý định và tránh nhầm lẫn khi chuyển mã sang callback khác.

### 4.3. Interpolation giúp hình ảnh mượt hơn nhưng không thay đổi nhịp vật lý

Khi render nhanh hơn bước vật lý, đối tượng Rigidbody có thể trông giật nhẹ vì Transform hiển thị thay đổi theo nhịp fixed. Các lựa chọn **Rigidbody Interpolation** (khi phù hợp) giúp nội suy hình ảnh giữa những trạng thái vật lý.

Interpolation **không làm `FixedUpdate` chạy mỗi frame** và không biến bước vật lý thành bước render. Nó chỉ cải thiện cách hiển thị giữa các bước đã mô phỏng. Cần đo và kiểm tra kết hợp Camera, Collider và vật lý trên thiết bị đích.

## 5. `Time.timeScale` — tốc độ đồng hồ gameplay

**`Time.timeScale`** là hệ số điều chỉnh tốc độ thời gian game so với thời gian thực:

| `timeScale` | Ý nghĩa thông dụng | Điều sẽ xảy ra với timer dùng `deltaTime` |
| ---: | --- | --- |
| `1f` | Tốc độ bình thường | Một giây thực gần bằng một giây game trong điều kiện mô phỏng bình thường. |
| `0.5f` | Slow Motion 50% | Một giây thực làm timer tiến khoảng 0,5 giây game. |
| `0.25f` | Slow Motion mạnh | Một giây thực làm timer tiến khoảng 0,25 giây game. |
| `0f` | Tạm dừng thời gian game | `deltaTime` trong `Update` bằng 0; timer kiểu đó ngừng tiến. |
| `2f` | Gameplay nhanh gấp đôi | Một giây thực làm timer tiến khoảng 2 giây game, tùy giới hạn mô phỏng. |

Lưu ý: `timeScale` tác động tới **đồng hồ game**, không phải một nút “dừng mọi hệ thống”. `Update` và UI có thể tiếp tục được gọi khi `timeScale = 0`; chỉ logic sử dụng thời gian đã scale mới tự dừng theo hệ số này. Audio, Animator, ParticleSystem, task và các hệ thống khác có chính sách thời gian riêng.

### 5.1. Tác động khi Pause

Với `Time.timeScale = 0f`:

- `Time.deltaTime` trong `Update` thường là **0**.
- `Time.unscaledDeltaTime` vẫn ghi nhận thời gian không chịu timeScale cho những frame đang được xử lý.
- `FixedUpdate` gắn với bước mô phỏng thời gian game **không được gọi tiếp trong lúc gameplay bị pause** theo cơ chế thông thường.
- Coroutine chờ `WaitForSeconds` không hoàn thành chỉ bằng cách đợi thời gian thực khi `timeScale = 0`.
- Coroutine chờ `WaitForSecondsRealtime` có thể tiếp tục được đánh thức dựa trên thời gian thực, nếu MonoBehaviour/GameObject và ứng dụng vẫn ở trạng thái phù hợp.
- `Update` vẫn có thể nhận input và cập nhật menu tạm dừng; cần chọn đúng đồng hồ để menu vẫn có animation/đếm giờ.

**`timeScale = 0` không thay thế cho quản lý trạng thái Pause hoàn chỉnh.** Một trò chơi còn có thể cần dừng input gameplay, khóa thao tác, đặt AudioListener.pause khi phù hợp, đổi Animator sang thời gian không scale hoặc đưa UI vào trạng thái riêng.

### 5.2. `timeScale` và `fixedDeltaTime` có phải cùng một biến?

Không. Hai biến có trách nhiệm khác nhau:

- `timeScale` thay **tốc độ thời gian game trôi so với thời gian thực**.
- `fixedDeltaTime` thay **độ dài mỗi bước mô phỏng fixed theo giây thời gian game**.

Ví dụ cấu hình `fixedDeltaTime = 0.02f`:

- `timeScale = 1f` → xấp xỉ 50 bước fixed trên **một giây thực** khi máy theo kịp.
- `timeScale = 0.5f`, giữ fixed step như cũ → xấp xỉ 25 bước fixed trên **một giây thực**, mỗi bước vẫn ứng với 0,02 giây game.

Một số dự án muốn **giữ gần như cùng số bước vật lý trên một giây thực** khi Slow Motion để mô phỏng mịn hơn. Trong trường hợp đó, họ có thể chủ động giảm cả `fixedDeltaTime` theo timeScale:

```csharp
// Ví dụ chính sách khi scale > 0; cần lưu giá trị trước khi thay.
float originalFixedStep = Time.fixedDeltaTime;
float slowScale = 0.5f;

Time.timeScale = slowScale;
Time.fixedDeltaTime = originalFixedStep * slowScale;

// Khi kết thúc Slow Motion:
Time.timeScale = 1f;
Time.fixedDeltaTime = originalFixedStep;
```

Ví dụ trên giả định tốc độ bình thường ban đầu là 1. Trong dự án thực, nên lưu **giá trị timeScale ban đầu** và quản lý các thay đổi thời gian tập trung; nếu code khác cũng chỉnh hai biến này thì rất dễ khôi phục sai. Giảm `fixedDeltaTime` có thể tăng số lần tính vật lý trên một giây thực, đồng nghĩa tăng chi phí CPU. **Không bắt buộc phải đổi fixedDeltaTime khi đổi timeScale**; chọn theo thiết kế mô phỏng và đo hiệu năng.

Không đặt `Time.fixedDeltaTime = 0f` khi Pause để “dừng” vật lý. `timeScale = 0f` đã dừng tiến thời gian vật lý theo cách thường dùng; luôn duy trì fixed step hợp lệ để phục hồi.

## 6. Thời gian không chịu `timeScale`: chọn đúng loại đồng hồ

Unity cung cấp nhiều API để dùng **thời gian không bị làm chậm/dừng bởi `Time.timeScale`**.

| API | Ý nghĩa | Tình huống điển hình |
| --- | --- | --- |
| `Time.unscaledDeltaTime` | Khoảng thời gian không scale giữa các frame; trong `FixedUpdate` tương ứng bước fixed unscaled. | Animation UI, đồng hồ thực đếm theo frame, hiệu ứng Pause Menu. |
| `Time.unscaledTime` | Thời gian không scale tích lũy từ lúc trò chơi bắt đầu theo đồng hồ Unity. | Mốc bắt đầu/kết thúc khi timeScale có thể thay đổi. |
| `Time.realtimeSinceStartup` | Thời gian thực đã trôi từ lúc ứng dụng bắt đầu, không chịu timeScale. | Đo khoảng thời gian thực; có thể dùng bản `AsDouble` khi cần độ chính xác cao hơn. |
| `Time.fixedUnscaledDeltaTime` | Khoảng bước fixed không scale khi đang trong ngữ cảnh FixedUpdate. | Phân tích thời gian fixed độc lập với scale; không làm `FixedUpdate` tiếp tục được gọi khi Pause. |
| `WaitForSecondsRealtime` | Chờ theo thời gian không scale trong coroutine. | Menu tạm dừng, thông báo cần tự tắt sau vài giây thực. |
| `Time.time` / `Time.deltaTime` | Thời gian game chịu timeScale. | Cooldown gameplay, tốc độ di chuyển, thời gian trận đấu. |

Khi cần thời gian thực cho **logic lâu chạy** hoặc để tránh mất độ chính xác của số `float` sau nhiều giờ, cân nhắc các biến thể `double` được phiên bản Unity hỗ trợ, như `Time.realtimeSinceStartupAsDouble`. Nếu thiết kế cần thời gian ngoài ứng dụng hoặc đồng bộ máy chủ, đồng hồ từ lúc app chạy **không thay thế** thời gian máy chủ và giao thức đồng bộ.

### 6.1. Vì sao UI Pause cần `unscaledDeltaTime`?

Hãy tưởng tượng menu Pause có thanh tiến trình hiện trong 0,3 giây. Nếu animation viết:

```csharp
progress += Time.deltaTime / 0.3f;
```

thì ngay khi `Time.timeScale = 0f`, thanh tiến trình **ngừng chạy**, menu có thể kẹt ở trạng thái nửa mở.

Đổi thành:

```csharp
progress = Mathf.Clamp01(
    progress + Time.unscaledDeltaTime / 0.3f);
```

thì UI vẫn chạy khi thời gian game dừng. Quy tắc này áp dụng cả khi tự tính fade bằng `Mathf.Lerp`/`MoveTowards`, bộ đếm thời gian thực hoặc thanh loading cần chạy trong Pause.

### 6.2. Ví dụ hai bộ đếm độc lập

```csharp
using UnityEngine;

public sealed class DualCountdown : MonoBehaviour
{
    [SerializeField, Min(0f)] private float duration = 5f;

    private float gameplayRemaining;
    private float realtimeRemaining;

    private void OnEnable()
    {
        gameplayRemaining = duration;
        realtimeRemaining = duration;
    }

    private void Update()
    {
        gameplayRemaining = Mathf.Max(
            0f, gameplayRemaining - Time.deltaTime);

        realtimeRemaining = Mathf.Max(
            0f, realtimeRemaining - Time.unscaledDeltaTime);
    }
}
```

Giả sử hai biến bắt đầu ở 5 giây và bạn Pause game ngay sau khi chạy. Sau **3 giây thực** với nhiều frame cập nhật:

- `gameplayRemaining` vẫn gần **5** vì thời gian game không tiến.
- `realtimeRemaining` giảm còn gần **2**.

Đây là sự khác biệt theo **yêu cầu gameplay**, không phải một API đúng còn API kia sai. Chọn một đồng hồ nhất quán cho mỗi tính năng.

### 6.3. Đồng hồ đo thời lượng thực không phải đồng hồ ngày/giờ

`Time.realtimeSinceStartup` dùng để đo **elapsed time từ khi app bắt đầu**. Nó không biểu diễn lịch ngày tháng hay múi giờ. Nếu bạn làm sự kiện trực tuyến, hạn dùng giao dịch hoặc phần thưởng theo lịch thực, phải đánh giá yêu cầu **chống đổi đồng hồ thiết bị** và có thể dùng thời gian từ máy chủ.

Đừng dùng `Time.time` (có thể bị làm chậm/đặt Pause) để đo thời gian vận hành thực của ứng dụng hoặc chênh lệch thời gian tải Asset.

## 7. Coroutine: `WaitForSeconds` và `WaitForSecondsRealtime`

Coroutine là cách sắp xếp công việc qua nhiều frame trong Unity. Hai lệnh chờ rất giống tên nhưng dùng **hai đồng hồ khác nhau**:

| Coroutine yield | Dùng thời gian | Khi `timeScale = 0` |
| --- | --- | --- |
| `yield return new WaitForSeconds(2f)` | **Scaled game time**. | Không hoàn tất chờ 2 giây chỉ nhờ thời gian thực tiếp tục trôi. |
| `yield return new WaitForSecondsRealtime(2f)` | **Unscaled time**. | Có thể hoàn tất sau khoảng 2 giây thực, khi coroutine còn hợp lệ và có frame cập nhật. |
| `yield return null` | Chờ tới frame kế tiếp. | Vẫn có thể được tiếp tục khi frame render tiếp diễn, dù `timeScale = 0`. |
| `yield return new WaitForFixedUpdate()` | Nhịp FixedUpdate. | Không có bước fixed bình thường để tiếp tục trong thời gian game bị pause. |

`WaitForSeconds` tính thời điểm bắt đầu chờ và thời điểm trở lại theo lịch coroutine của Unity; không nên kỳ vọng nó resume đúng **từng mili giây**. Coroutine thường tiếp tục ở frame đủ điều kiện tiếp theo, nên sự kiện có thể trễ thêm một khoảng nhỏ, nhất là khi khung hình dài.

### 7.1. Ví dụ mã đầy đủ: `WaitModesDemo.cs`

```csharp
using System.Collections;
using UnityEngine;

public sealed class WaitModesDemo : MonoBehaviour
{
    [ContextMenu("Compare Wait Modes")]
    private void CompareWaitModes()
    {
        if (!Application.isPlaying || !isActiveAndEnabled)
        {
            Debug.LogWarning(
                "Chạy Play Mode và bật Component để thử.", this);
            return;
        }

        StopAllCoroutines(); // Demo: không giữ các lần thử trước.
        StartCoroutine(WaitGameSeconds());
        StartCoroutine(WaitRealSeconds());
    }

    private IEnumerator WaitGameSeconds()
    {
        Debug.Log("Scaled: bắt đầu chờ 2 giây game.", this);
        yield return new WaitForSeconds(2f);
        Debug.Log("Scaled: hoàn tất chờ.", this);
    }

    private IEnumerator WaitRealSeconds()
    {
        Debug.Log("Unscaled: bắt đầu chờ 2 giây thực.", this);
        yield return new WaitForSecondsRealtime(2f);
        Debug.Log("Unscaled: hoàn tất chờ.", this);
    }

    private void OnDisable()
    {
        StopAllCoroutines();
    }
}
```

Để thử: gọi **Compare Wait Modes** bằng menu ngữ cảnh Component khi đang Play, sau đó nhanh chóng Pause bằng script ở mục 9. Sau khoảng 2 giây thực, coroutine **Unscaled** có thể ghi Log hoàn tất, còn **Scaled** sẽ còn chờ cho đến khi bạn Resume và có đủ thời gian game.

`StopAllCoroutines` trong bài chỉ áp dụng cho coroutine được khởi chạy **trên MonoBehaviour này**. Trong hệ thống lớn, nên giữ handle riêng để dừng chính xác công việc, tránh vô tình dừng các coroutine không liên quan.

**Không nhầm coroutine với một background thread.** Nội dung chạy giữa các lần `yield` vẫn thường được thực hiện trong main thread của Unity. `WaitForSecondsRealtime` không chuyển một phép tính nặng sang thread khác và không giúp tránh đơ frame nếu bạn làm việc nặng trong cùng frame.

## 8. Bất đồng bộ và thời gian: cần phân biệt thêm một tầng

Trong C#, `async/await` và `Task.Delay` sử dụng cơ chế bất đồng bộ riêng. **`Task.Delay(2000)` không tương đương trực tiếp với `WaitForSeconds(2f)`**, vì:

- `Task.Delay` theo thời gian thực của cơ chế Task/.NET, không tự bị chậm bởi `Time.timeScale`.
- Coroutine dùng các loại `yield` của Unity theo lịch cập nhật trên main thread.
- Sau `await`, mã có thể trở về ngữ cảnh đồng bộ nếu được capture phù hợp; không nên giả định mọi continuation đều được phép thao tác Unity API hoặc GameObject từ thread bất kỳ.
- Tắt GameObject hoặc đặt `timeScale = 0f` **không tự hủy** mọi Task đã khởi chạy. Cần `CancellationToken` hoặc cơ chế quản lý vòng đời khi có tác vụ có thể trả kết quả muộn.

Ví dụ tình huống: tải icon cho menu Pause bằng một API async. Khi game Pause, thao tác tải vẫn có thể chạy. Nhưng nếu menu bị hủy trước khi tải xong, continuation không nên tự ý gán Texture cho đối tượng đã bị hủy. Hãy kiểm tra cancellation và vòng đời trước khi cập nhật UI.

**Quy tắc:** chọn thời gian scaled/unscaled là một quyết định, còn chọn coroutine/Task/Job là một quyết định khác. Đừng kết luận một thao tác là “thời gian thực” chỉ vì nó dùng `async`.

## 9. Thực hành Unity: so sánh Update, FixedUpdate và Pause

Bài thực hành này không đòi Input System package. Người học sẽ tạo **hai GameObject**, một đối tượng chuyển động theo frame và một đối tượng theo bước vật lý. Một script riêng cung cấp menu **Pause / Resume / Slow Motion** qua IMGUI để so sánh đồng hồ.

**Chuẩn bị:** một dự án Unity C# có Scene 3D, mở **Hierarchy, Scene, Game, Inspector, Project, Console**. Tạo `Assets/Scripts` nếu cần. Mỗi script sau lưu đúng tệp `.cs` tương ứng và gắn lên đúng GameObject.

### Bước 1 — Viết `TimeDomainsPlayground.cs`

```csharp
using UnityEngine;

public sealed class TimeDomainsPlayground : MonoBehaviour
{
    [SerializeField, Min(0f)] private float frameSpeed = 3f;

    private float originalTimeScale;
    private float gameElapsed;
    private float realElapsed;

    private void Awake()
    {
        // Ví dụ có quyền quản lý timeScale trong Scene demo này.
        originalTimeScale = Time.timeScale;
    }

    private void Update()
    {
        transform.position +=
            Vector3.right * (frameSpeed * Time.deltaTime);

        gameElapsed += Time.deltaTime;
        realElapsed += Time.unscaledDeltaTime;
    }

    private void OnGUI()
    {
        GUILayout.BeginArea(
            new Rect(10f, 10f, 330f, 230f), GUI.skin.box);

        GUILayout.Label("TIME DOMAINS DEMO");
        GUILayout.Label($"timeScale = {Time.timeScale:F2}");
        GUILayout.Label($"deltaTime = {Time.deltaTime:F4} s");
        GUILayout.Label($"unscaledDeltaTime = {Time.unscaledDeltaTime:F4} s");
        GUILayout.Label($"Game elapsed = {gameElapsed:F2} s");
        GUILayout.Label($"Real elapsed = {realElapsed:F2} s");

        if (GUILayout.Button("Pause (timeScale = 0)"))
        {
            Time.timeScale = 0f;
        }

        if (GUILayout.Button("Slow Motion (timeScale = 0.25)"))
        {
            Time.timeScale = 0.25f;
        }

        if (GUILayout.Button("Resume (original timeScale)"))
        {
            Time.timeScale = originalTimeScale;
        }

        GUILayout.EndArea();
    }

    private void OnDisable()
    {
        // Trả timeScale về giá trị ban đầu do demo đã thay đổi.
        Time.timeScale = originalTimeScale;
    }
}
```

**Điểm thiết kế:**

- `Update` di chuyển đối tượng trên trục X bằng `Time.deltaTime`, nên nó ngừng khi `timeScale = 0`.
- `gameElapsed` chỉ tích lũy thời gian game; `realElapsed` vẫn tiến khi Pause.
- Các nút `OnGUI` không dùng `deltaTime` để vận hành; có thể nhấn Resume khi game Pause.
- `OnDisable` phục hồi timeScale do chính demo kiểm soát, tránh để Scene khác còn bị Pause sau khi tắt Component.
- Script **không đổi `Time.fixedDeltaTime`**; khi Slow Motion, nhịp fixed theo thời gian thực sẽ giảm như đã giải thích ở mục 5.

**Không dùng mẫu `OnDisable` này tùy tiện trong game nhiều hệ thống quản lý Pause.** `Time.timeScale` là trạng thái toàn cục; nếu nhiều script cùng thay nó, một script tắt có thể ghi đè trạng thái mà script khác muốn giữ. Dự án thật nên có một **Time/Pause Manager** giữ quyền sở hữu thay đổi và khôi phục giá trị.

### Bước 2 — Tạo và cấu hình các GameObject

1. Trong Hierarchy, tạo Cube `FrameCube`, đặt **Position = (-3, 0.5, 0)**.
2. Gắn `TimeDomainsPlayground` vào `FrameCube`; để **Frame Speed = 3**.
3. Tạo Cube thứ hai `PhysicsCube`, đặt **Position = (1.5, 0.5, 0)**.
4. Thêm **Rigidbody** vào `PhysicsCube`, bật **Is Kinematic** và có thể bật **Interpolation = Interpolate** để quan sát hiển thị mượt hơn.
5. Gắn script `FixedStepMover` ở mục 4.1 lên `PhysicsCube`, đặt **Speed = 2**.
6. Điều chỉnh Main Camera để thấy cả hai Cube trong Game view; dùng Scene view để căn góc nếu cần.
7. Lưu Scene trước khi Play, chẳng hạn `Assets/Scenes/TimeDomainsPractice.unity`.

**Cả hai Cube đều bắt đầu di chuyển khi Play**, nhưng một Cube cập nhật qua `Update`, Cube còn lại qua `FixedUpdate`. Không cần đặt cùng tốc độ vì mục tiêu là phân biệt **nhịp cập nhật và đồng hồ**, không so độ xa tuyệt đối.

### Bước 3 — Chạy ở tốc độ bình thường

1. Nhấn **Play** và quan sát Game view.
2. Trong HUD, ghi nhận `timeScale = 1.00` nếu project bắt đầu với mặc định 1.
3. `gameElapsed` và `realElapsed` tăng với tốc độ gần nhau.
4. `FrameCube` di chuyển dọc trục X; `PhysicsCube` di chuyển dọc trục Z.
5. Xem `deltaTime` thay đổi giữa các frame — giá trị không nhất thiết cố định.

Nếu không thấy hai Cube, kiểm tra Camera, vị trí, hướng quan sát và scale. Với PhysicsCube, bảo đảm `Rigidbody.isKinematic` được bật; với FrameCube, bảo đảm script enabled.

### Bước 4 — Bật Slow Motion

1. Nhấn **Slow Motion (timeScale = 0.25)** trên HUD.
2. Quan sát tốc độ dịch chuyển của cả hai Cube **chậm lại theo thời gian thực**.
3. So sánh `gameElapsed` với `realElapsed`: mỗi giây thực ở chế độ này, biến game tăng khoảng **0,25 giây**, còn biến real tăng gần **1 giây** khi ứng dụng tiếp tục render.
4. Giá trị `Time.unscaledDeltaTime` không bị nhân 0,25; `Time.deltaTime` chịu nhân hệ số timeScale.
5. Quan sát rằng PhysicsCube cập nhật theo các bước fixed, **không phải mỗi lần FrameCube Update**.

**Lưu ý:** số bước vật lý mà Unity thực hiện trên mỗi giây thực có thể giảm khi timeScale nhỏ nếu bạn giữ nguyên fixedDeltaTime. Vì thế chuyển động kinematic có thể nhìn kém mượt hơn; trong dự án thật hãy cân nhắc Interpolation, fixed step và chi phí CPU.

### Bước 5 — Pause và Resume

1. Nhấn **Pause (timeScale = 0)**.
2. **FrameCube** ngừng dịch chuyển vì `Time.deltaTime = 0`.
3. **PhysicsCube** ngừng tiến vì các bước vật lý fixed không tiếp tục được mô phỏng khi Pause theo cơ chế thông thường.
4. HUD vẫn hiển thị; `realElapsed` tiếp tục tăng, còn `gameElapsed` đứng yên.
5. Nhấn **Resume** và xác nhận hai Cube tiếp tục chạy.
6. Thử nhấn **Slow Motion** sau Pause để xác nhận có thể chuyển từ Pause sang thời gian game chậm mà không phải gọi `FixedUpdate` thủ công.

Nếu bạn tắt component quản lý HUD ngay trong lúc Pause, `OnDisable` của demo sẽ khôi phục timeScale. Việc này là **hành vi có chủ đích của bài thực hành**, không phải quy tắc mặc định của Unity.

### Bước 6 — So sánh coroutine

1. Tạo GameObject rỗng `WaitTester`.
2. Gắn `WaitModesDemo` ở mục 7.1.
3. Trong Play Mode, chọn menu ngữ cảnh **Compare Wait Modes** của Component.
4. Ngay sau khi thấy hai thông báo bắt đầu chờ, nhấn **Pause** trên HUD.
5. Giữ Pause hơn 2 giây thực. Quan sát coroutine Unscaled có thể ghi Log hoàn tất, còn coroutine Scaled chưa hoàn tất nếu thời gian game chưa đủ.
6. Nhấn **Resume**; sau khi đủ tổng 2 giây game, coroutine Scaled ghi Log.
7. Dừng Play và lưu những thay đổi Scene cần giữ **ở Edit Mode**.

Không cần kỳ vọng Log xuất hiện đúng tại mili giây thứ 2000: coroutine tiếp tục theo frame và lịch của Unity; nếu application bị ẩn/tạm ngừng render, kết quả có thể xuất hiện muộn.

### Bước 7 — Bài thử nghiệm đối chiếu FPS

Để kiểm tra ý nghĩa của `deltaTime`, trong môi trường kiểm soát hãy quan sát hai khoảng chạy có FPS khác nhau. Có thể thay cấu hình `Application.targetFrameRate` hoặc VSync phù hợp để tạo sự khác biệt (chú ý một số platform/Editor có thể không đạt chính xác mức đặt).

**Điều cần đo:** trong cùng lượng **thời gian game** và cùng tốc độ cấu hình, FrameCube dùng `deltaTime` phải di chuyển gần cùng quãng đường, dù số frame có thể khác. Nếu đổi thành một hằng số dịch chuyển mỗi `Update`, quãng đường trên mỗi giây thực sẽ lệ thuộc rõ hơn vào FPS.

Không sửa kịch bản bản build thực chỉ để ép FPS trong ví dụ; mục đích là hiểu phép tính, và có thể hoàn thành bài học dù không thay FPS.

## 10. Cách lựa chọn thời gian theo tính năng

Không có một loại thời gian luôn đúng cho toàn bộ trò chơi. Hãy xác định **tính năng phải phản ứng thế nào khi Slow Motion/Pause** rồi chọn API.

| Tính năng | Đồng hồ thường phù hợp | Lý do |
| --- | --- | --- |
| Di chuyển GameObject không do vật lý kiểm soát | `Time.deltaTime` trong `Update` | Vận tốc theo giây game, không phụ thuộc số frame. |
| Chuyển động Rigidbody kinematic qua bước vật lý | `Time.fixedDeltaTime` trong `FixedUpdate` | Tính khoảng dịch chuyển theo một bước mô phỏng cố định. |
| Tạo lực cho Rigidbody động | API vật lý trong `FixedUpdate`, chú ý đơn vị lực | Bộ giải vật lý tự xử lý tích phân; không tự nhân deltaTime vào mọi lệnh lực. |
| Cooldown vũ khí bị Pause/Slow Motion | `Time.deltaTime` hoặc `WaitForSeconds` | Game Pause thì cooldown cũng dừng. |
| Animation tự viết cho Pause Menu | `Time.unscaledDeltaTime` | Menu tiếp tục chuyển động khi game dừng. |
| Tự đóng thông báo sau 3 giây thực | `Time.unscaledDeltaTime` hoặc `WaitForSecondsRealtime` | Không bị kéo dài do Slow Motion. |
| Đo thời gian tải Scene hoặc thao tác thật | `Time.realtimeSinceStartup` và biến thể phù hợp | Không bị timeScale làm sai phép đo. |
| Hệ thống tính toán online dựa vào thời điểm máy chủ | Đồng hồ/định danh do hệ thống mạng cung cấp | Thời gian kể từ khi game khởi động không xác định thời điểm toàn cục. |
| Animator/ParticleSystem cần chạy khi Pause | Chế độ thời gian **unscaled** mà chính hệ thống hỗ trợ | `timeScale = 0` không có nghĩa mọi animation/particle tự tiếp tục. |

### 10.1. Trường hợp nâng cao: Animation và ParticleSystem

Một số hệ thống Unity có lựa chọn update mode riêng. Ví dụ Animator có chế độ thời gian không scale (theo các API/version tương ứng), ParticleSystem có thiết lập dùng unscaled time. Nếu menu Pause chứa Animator vẫn dừng khi Pause, **không nhất thiết do `Time.unscaledDeltaTime` sai**: Animator có thể đang dùng chế độ thời gian bình thường.

Hãy kiểm tra **update mode của chính hệ thống** và thiết lập của Asset/Component, thay vì cố chỉnh `timeScale` toàn cục cho phù hợp một UI riêng.

### 10.2. Trường hợp nâng cao: LateUpdate, camera và physics interpolation

Camera bám theo đối tượng di chuyển trong `Update` thường dùng `LateUpdate` để có cơ hội cập nhật sau chuyển động của gameplay trong frame hiện tại. Nếu Camera bám Rigidbody cập nhật bằng `FixedUpdate`, có thể cần bật interpolation phù hợp hoặc tổ chức cách lấy vị trí khác để tránh giật.

Không tự động thay mọi tính toán Camera thành `fixedDeltaTime` chỉ vì mục tiêu có Rigidbody. Cần xét **thời điểm render** và mục tiêu muốn trơn tru hay đồng bộ vật lý.

## 11. Đọc các đại lượng thời gian mà không nhầm đơn vị

Trong những câu dưới đây, giả sử máy theo kịp mô phỏng, không có frame spike và `fixedDeltaTime = 0.02f`.

### 11.1. Di chuyển theo `Update`

Nhân vật chạy tốc độ **4 đơn vị/giây game**. Một frame có `Time.deltaTime = 0.016f`:

\[
\Delta x = 4 \times 0.016 = 0.064\ \text{đơn vị}.
\]

Nếu frame kế tiếp có `deltaTime = 0.032f`, dịch chuyển bước đó là **0,128 đơn vị**. Tốc độ thiết kế vẫn là 4 đơn vị trên **một giây game**, không phải 4 đơn vị mỗi frame.

### 11.2. Bước fixed

Đối tượng kinematic có tốc độ **5 đơn vị/giây game**, với `fixedDeltaTime = 0.02f`:

\[
\Delta x_{\text{fixed}} = 5 \times 0.02 = 0.1\ \text{đơn vị/bước}.
\]

Nếu có hai lần `FixedUpdate` trong một frame, tổng quãng đường tính qua hai bước là **0,2 đơn vị**. Điều này không có nghĩa frame render đó luôn dài 0,04 giây thực; đó là tổng thời gian **mô phỏng fixed được xử lý**.

### 11.3. Slow Motion và hai đồng hồ

Đặt `timeScale = 0.25f` trong **8 giây thực**:

- Thời gian game tích lũy lý tưởng: **2 giây game**.
- Timer dùng `unscaledDeltaTime`: tiến gần **8 giây**.
- Timer dùng `deltaTime`: tiến gần **2 giây**.
- Vật lý với `fixedDeltaTime = 0.02f`: xấp xỉ **100 bước fixed** trong 8 giây thực, nếu mô phỏng theo kịp và không có tình huống đặc biệt.

Đổi cả fixedDeltaTime thành 0,005 giây game sẽ khiến số bước mô phỏng trong 8 giây thực tăng lên khoảng **400**, tương đương nhiều lần tính toán hơn cho cùng tổng thời gian game. Vì vậy việc giảm fixed step khi Slow Motion phải cân bằng CPU và chất lượng mô phỏng.

## 12. Bẫy thường gặp và cách kiểm tra

| Dấu hiệu | Nguyên nhân phổ biến | Cách sửa/kiểm tra |
| --- | --- | --- |
| Nhân vật chạy nhanh hơn trên máy FPS cao | Cộng khoảng cách cố định mỗi `Update`. | Tính tốc độ theo `Time.deltaTime`. |
| Di chuyển trong `Update` vẫn phụ thuộc FPS | Dùng `Time.fixedDeltaTime` trong `Update`. | Đổi sang `Time.deltaTime` trong frame update. |
| Vật lý rung/không ổn định | Đổi Transform của Rigidbody động tùy ý trong `Update`, hoặc mô hình vật lý không đúng. | Dùng API Rigidbody và callback fixed thích hợp; xem Interpolation. |
| Rigidbody phản ứng lực yếu/khác dự kiến | Nhân thêm `fixedDeltaTime` vào `AddForce` mà không xét ForceMode và đơn vị. | Xác định lực, gia tốc hay impulse; để physics tự tích phân khi API đã đảm nhiệm. |
| Pause làm menu không fade/mở được | Menu dùng `deltaTime` nên tốc độ bằng 0. | Dùng `unscaledDeltaTime` hoặc update mode unscaled. |
| Coroutine không hoàn tất khi Pause | Dùng `WaitForSeconds` với scaled time. | Nếu cần thời gian thực, dùng `WaitForSecondsRealtime`. |
| Timer gameplay vẫn chạy khi Pause | Dùng `unscaledDeltaTime` không đúng yêu cầu. | Dùng thời gian scaled hoặc xét trạng thái Pause của tính năng. |
| Timer UI bị kéo dài khi Slow Motion | Sử dụng `Time.time`/`deltaTime` cho UI real-time. | Chọn đồng hồ unscaled cho UI. |
| `FixedUpdate` ít được gọi khi Slow Motion | Giữ `fixedDeltaTime` nhưng giảm `timeScale`. | Hiểu tần suất fixed theo giây thực; chỉ đổi fixed step nếu cần, đo CPU. |
| CPU tăng sau khi thay `fixedDeltaTime` rất nhỏ | Có quá nhiều bước mô phỏng trong một giây. | Chọn fixed step cân bằng độ chính xác và hiệu năng. |
| Task tiếp tục sửa UI sau khi đóng menu | `Task` không tự bị hủy vì `timeScale = 0` hoặc GameObject disabled. | Quản lý cancellation và vòng đời đối tượng. |
| Debug timer sai khi frame bị đơ rất lâu | `deltaTime` chịu giới hạn/cơ chế bù thời gian; bản thân mô phỏng cũng bị trễ. | Nếu đo thời gian thực, dùng unscaled/realtime và phân biệt thời gian mô phỏng. |
| Pause được gỡ mà game vẫn có tốc độ khác thường | Nhiều script cùng chỉnh `Time.timeScale` hoặc quên khôi phục. | Chỉ định một chủ sở hữu Time Manager, lưu/khôi phục đúng trạng thái. |
| Animation UI đứng yên dù dùng unscaled timer | Animator/ParticleSystem dùng update mode scaled hoặc object inactive. | Kiểm tra update mode và vòng đời Component riêng. |

### 12.1. `Time.maximumDeltaTime` và frame spike

Một khung hình rất dài không chỉ là “`deltaTime` lớn”. Unity có thiết lập **Maximum Allowed Timestep** tương ứng `Time.maximumDeltaTime`, được dùng để hạn chế độ dài thời gian game báo cho một số lượt cập nhật và ngăn việc bù vật lý vô hạn sau một frame quá chậm.

Hệ quả là `Time.deltaTime` **không nhất thiết bằng chính xác số giây thực đã trôi** trong một đợt giật kéo dài. Với gameplay thông thường, cơ chế này giúp ứng dụng giữ trạng thái mô phỏng có thể kiểm soát; khi đo thời lượng tải hoặc thời gian thực, hãy dùng API unscaled/realtime thích hợp.

Nếu FPS giảm mạnh, đừng khắc phục bằng việc tự ý tăng `Time.maximumDeltaTime` thật cao: điều đó có thể khiến Unity cố thực hiện quá nhiều bước fixed trong một frame. Đo nguyên nhân CPU/GC/physics bằng Profiler trước khi đổi cấu hình.

## 13. Kiểm thử hiệu năng và tính đúng trên thiết bị đích

Với game Unity sử dụng vật lý, UI và hiệu ứng, lựa chọn đồng hồ ảnh hưởng cả gameplay lẫn hiệu năng.

Quy trình đo đơn giản:

1. Chuẩn bị một Scene nhỏ có đối tượng chuyển động, timer và HUD (như bài thực hành).
2. Ghi nhận quãng đường sau một khoảng **thời gian game** xác định ở FPS khác nhau nếu có thể.
3. Thử `timeScale = 1`, `0.5`, `0.25` và `0`; so sánh đồng hồ gameplay với đồng hồ unscaled.
4. Quan sát số lần fixed callback và độ mượt của Rigidbody; thử Interpolation khi phù hợp.
5. Dùng **Unity Profiler** xem **CPU Usage**, **Physics** và frame time, đặc biệt khi cân nhắc giảm `fixedDeltaTime`.
6. Kiểm tra trên **thiết bị đích**: Editor có overhead riêng, tốc độ khung hình thực tế trên mobile/console/PC có thể khác.
7. Đảm bảo khi thoát Scene hoặc ngừng Play, hệ thống Pause/Time Manager không để `timeScale` ở giá trị sai cho màn chơi tiếp theo.

Không nên chỉ so FPS trung bình. Một game 60 FPS trung bình nhưng có frame spike lớn vẫn có thể tạo trải nghiệm giật, nhất là khi logic timer, vật lý và UI đang dùng các cơ chế thời gian khác nhau.

## 14. Bài luyện tập tự kiểm tra

Hãy tự giải thích hoặc tính toán trước khi xem phần tự đối chiếu.

### Bài 1 — FPS và vận tốc

Một đối tượng di chuyển với tốc độ **6 đơn vị/giây game** trong `Update`. Hãy viết dòng C# dịch chuyển theo trục X, sau đó tính khoảng cách lý tưởng của **một frame dài 0,025 giây game**.

### Bài 2 — FixedUpdate

`Time.fixedDeltaTime = 0.02f`; một Rigidbody kinematic cần tiến **4 đơn vị/giây game** dọc trục Z.

1. Cần dịch chuyển bao nhiêu đơn vị trên mỗi lần `FixedUpdate`?
2. Nếu một frame render có ba bước fixed thì tổng quãng đường qua ba bước là bao nhiêu?
3. Vì sao không thể kết luận `FixedUpdate` luôn được gọi đúng một lần cho mỗi frame?

### Bài 3 — Scaled và unscaled

Hai đồng hồ bắt đầu cùng giá trị 0. Người chơi bật `timeScale = 0.5f` trong **10 giây thực**, không có frame spike đáng kể. Một đồng hồ cộng `Time.deltaTime`, đồng hồ còn lại cộng `Time.unscaledDeltaTime`.

Hãy ước lượng giá trị cuối của từng đồng hồ.

### Bài 4 — Pause Menu

Một popup Pause phải biến mất sau **3 giây thực**, ngay cả khi `timeScale = 0`. Bạn chọn `WaitForSeconds` hay `WaitForSecondsRealtime`? Nếu popup tự làm animation qua `Update`, nên tích lũy bằng đại lượng thời gian nào?

### Bài 5 — Lựa chọn vật lý

Một lập trình viên dùng:

```csharp
private void FixedUpdate()
{
    rb.AddForce(Vector3.forward * acceleration * Time.fixedDeltaTime,
                ForceMode.Acceleration);
}
```

Giả sử `acceleration` đã có đơn vị gia tốc (đơn vị chiều dài/giây²). Phép nhân thêm `fixedDeltaTime` có cần không? Giải thích.

### Bài 6 — Chọn timeScale hay fixedDeltaTime

Một trò chơi đặt `timeScale = 0.25f`, giữ `fixedDeltaTime = 0.02f`. Hỏi:

1. Trong 4 giây thực, thời gian game lý tưởng tăng bao nhiêu?
2. Có khoảng bao nhiêu bước fixed nếu ứng dụng theo kịp?
3. Điều gì thay đổi về số bước nếu cố tình giảm fixedDeltaTime xuống 0,005f?

### Bài 7 — Coroutine và Task

Trong một màn Pause, một coroutine dùng `WaitForSeconds(5f)` và một Task dùng `Task.Delay(5000)`. Cả hai được kích hoạt trước khi Pause. Chúng có nhất thiết hoàn thành cùng thời điểm không? Một Task tự biến mất khi GameObject bị vô hiệu hóa không?

### Bài 8 — Thiết kế tính năng

Một game cần:

- Cooldown bắn 0,8 giây game.
- Menu Pause fade-in trong 0,25 giây thực.
- Đo thời gian thực để hiển thị “đã chờ tải nội dung bao lâu”.
- Rigidbody kinematic tự di chuyển trong fixed step.

Hãy chọn API thời gian tương ứng cho mỗi nhu cầu và giải thích tại sao.

### Tự đối chiếu

1. **Bài 1:** `transform.position += Vector3.right * (6f * Time.deltaTime);`. Một frame 0,025 giây game dịch chuyển lý tưởng **0,15 đơn vị**.
2. **Bài 2:** Mỗi bước `4 × 0,02 = 0,08` đơn vị; ba bước là **0,24 đơn vị**. Nhịp render và fixed không trùng nhau; Unity có thể chạy 0/nhiều bước fixed trong một frame.
3. **Bài 3:** Scaled khoảng **5 giây game**; unscaled khoảng **10 giây thực** nếu frame tiếp tục được xử lý bình thường.
4. **Bài 4:** `WaitForSecondsRealtime(3f)`; animation viết trong `Update` dùng `Time.unscaledDeltaTime`.
5. **Bài 5:** Với `ForceMode.Acceleration`, không cần tự nhân thêm `fixedDeltaTime` theo cách minh họa; physics tích phân gia tốc qua bước thời gian. Có thể viết `rb.AddForce(Vector3.forward * acceleration, ForceMode.Acceleration);`.
6. **Bài 6:** Thời gian game gần **1 giây**; với bước 0,02 giây game có khoảng **50 bước**. Với bước 0,005 có khoảng **200 bước**, tăng chi phí mô phỏng nếu các điều kiện khác giống nhau.
7. **Bài 7:** Không nhất thiết. `WaitForSeconds` chờ theo thời gian game và sẽ đứng khi Pause; `Task.Delay` dùng cơ chế thời gian thực của Task, không tự bị timeScale điều chỉnh. Tắt GameObject không tự hủy Task; cần cơ chế cancellation nếu cần.
8. **Bài 8:** Cooldown dùng `deltaTime` hoặc `WaitForSeconds`; Pause UI dùng `unscaledDeltaTime`; đo chờ dùng `realtimeSinceStartup`/biến thể double; Rigidbody dùng `fixedDeltaTime` trong `FixedUpdate` cho phép tính dịch chuyển kiểu `MovePosition`.

## 15. Checklist khi dùng thời gian trong một hệ thống Unity

- [ ] Có xác định rõ “giây game” hay “giây thực” cho mỗi hành vi.
- [ ] Logic di chuyển chạy trong `Update` sử dụng `Time.deltaTime` khi cần tốc độ theo giây game.
- [ ] Logic Rigidbody phù hợp được đặt trong `FixedUpdate` và không nhân thời gian thừa vào API vật lý.
- [ ] `Time.fixedDeltaTime` được hiểu là kích thước bước mô phỏng, không phải FPS hay thời gian giữa hai frame render.
- [ ] Đã thử `timeScale = 0` và xác nhận Pause không làm kẹt UI cần chạy theo thời gian thực.
- [ ] Những timer chịu Slow Motion sử dụng thời gian scaled; những timer không chịu Slow Motion sử dụng đồng hồ unscaled.
- [ ] Coroutine dùng đúng `WaitForSeconds` hoặc `WaitForSecondsRealtime` theo yêu cầu.
- [ ] Task bất đồng bộ có cơ chế cancellation và kiểm tra vòng đời nếu có thể trả kết quả sau khi Scene/UI đóng.
- [ ] Không có nhiều Component tự ý thay `Time.timeScale` hoặc `Time.fixedDeltaTime` mà không quản lý quyền sở hữu.
- [ ] Đã cân nhắc frame spike và `Time.maximumDeltaTime` khi cần đo thời gian thực chính xác.
- [ ] Khi thay fixed step hoặc vật lý, đã đo CPU/frame time và độ mượt trên thiết bị đích.
- [ ] Trạng thái Pause/Slow Motion được phục hồi khi tính năng hoặc Scene kết thúc.

## 16. Ghi nhớ

**`Time.deltaTime`** là công cụ chủ đạo để quy đổi “đơn vị mỗi giây game” thành “đơn vị cho frame hiện tại” trong `Update`. **`Time.fixedDeltaTime`** biểu diễn bước mô phỏng fixed, hữu ích khi làm việc với vật lý trong `FixedUpdate`; đừng dùng nó như hằng số nhân mỗi frame render. **`Time.timeScale`** điều chỉnh tốc độ thời gian game, còn **`Time.unscaledDeltaTime`**, các mốc thời gian unscaled/realtime và **`WaitForSecondsRealtime`** phục vụ những tính năng cần tiếp tục hoạt động khi Slow Motion hoặc Pause.

Để trò chơi Unity có trải nghiệm nhất quán, hãy chọn **đúng đồng hồ theo yêu cầu của tính năng**, xác định rõ nơi cập nhật trong vòng đời `MonoBehaviour`, rồi kiểm thử với thay đổi FPS, timeScale, Scene và tải tài nguyên. Khi kết hợp vật lý, hình ảnh, âm thanh và bất đồng bộ, việc đo trên thiết bị đích giúp bạn cân bằng **tính đúng của thời gian**, **độ mượt** và **chi phí CPU/bộ nhớ**.
