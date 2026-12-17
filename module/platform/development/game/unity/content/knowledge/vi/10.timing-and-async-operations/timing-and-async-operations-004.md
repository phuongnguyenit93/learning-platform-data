# Sử dụng coroutine và lựa chọn điều kiện chờ

Trong Unity, nhiều hành vi diễn ra qua **nhiều frame**: mở cửa sau khi nhân vật đến gần, trì hoãn hiệu ứng nổ, chờ animation hoàn tất, chờ dữ liệu mạng hoặc tải một scene trước khi cho phép người chơi điều khiển. Nếu dùng một vòng lặp chờ liên tục trong `Update()` hoặc `while` không nhường quyền điều khiển, trò chơi có thể bị treo vì main thread không còn thời gian cập nhật hình ảnh, vật lý và giao diện.

**Coroutine** cho phép viết một chuỗi thao tác có những điểm **tạm dừng và tiếp tục** bằng `IEnumerator` và `yield return`. Coroutine đặc biệt hữu ích trong module **GAME_UNITY** khi phối hợp các hành vi `MonoBehaviour`, animation, hiệu ứng, âm thanh, tài nguyên và chuyển scene. Tuy nhiên, **mỗi loại chờ có ý nghĩa thời gian riêng**; dùng sai điều kiện chờ có thể khiến hiệu ứng chạy trong lúc Pause, đứng mãi tại màn hình tải hoặc cập nhật sai nhịp vật lý.

Bài thuộc chương **Thời gian và bất đồng bộ**, tập trung vào việc chọn và quản lý điều kiện chờ trong coroutine. Sau khi học, bạn có thể:

- Giải thích coroutine hoạt động như thế nào, vì sao nó **không phải thread** và khi nào nên dùng.
- Phân biệt `yield return null`, `WaitForSeconds`, `WaitForSecondsRealtime`, `WaitUntil`, `WaitWhile`, `WaitForFixedUpdate`, `WaitForEndOfFrame`.
- Chờ một coroutine khác, một `AsyncOperation` hoặc kết quả của `UnityWebRequest` theo đúng vòng đời.
- Dùng `StartCoroutine`, `StopCoroutine` và cơ chế hủy để tránh tác vụ cũ tiếp tục sau khi đối tượng/scene thay đổi.
- Thiết kế timeout, kiểm soát trạng thái lỗi và thử nghiệm trên Editor lẫn Player của nền tảng đích.

## 1. Coroutine là gì trong vòng lặp Unity?

Một coroutine là **phương thức trả về `IEnumerator`** mà Unity có thể thực thi thông qua `MonoBehaviour.StartCoroutine`. Khi gặp một giá trị `yield return`, Unity ghi nhớ trạng thái của bộ liệt kê và **tiếp tục ở thời điểm tương ứng** theo loại giá trị được yield.

Ví dụ tối thiểu:

```csharp
using System.Collections;
using UnityEngine;

public class DelayedEffect : MonoBehaviour
{
    private void Start()
    {
        StartCoroutine(ShowEffectLater());
    }

    private IEnumerator ShowEffectLater()
    {
        Debug.Log("Bắt đầu chờ.", this);

        yield return new WaitForSeconds(2f);

        Debug.Log("Đã chờ khoảng 2 giây theo thời gian game.", this);
    }
}
```

Khi Unity chạy `StartCoroutine(ShowEffectLater())`, phần đầu của iterator được thực thi đến điểm yield đầu tiên; sau đó Unity tiếp tục xử lý các công việc khác. Khi điều kiện chờ đạt, phần còn lại của coroutine được thực thi trong vòng cập nhật phù hợp.

### Những điều coroutine không làm

- **Không tạo một luồng nền (background thread)** để thực hiện phép tính nặng. Phần code C# của coroutine thông thường chạy trên **main thread** cùng với các API Unity. Vòng lặp tính toán tốn 200 ms trước điểm yield vẫn có thể làm khựng frame.
- **Không bảo đảm thời gian chính xác tới mili-giây**. Unity thường tiếp tục coroutine tại một frame đủ điều kiện, nên thời gian thực tế chịu ảnh hưởng của frame rate, thời gian xử lý frame và loại chờ.
- **Không tự biến thao tác đồng bộ thành bất đồng bộ.** `File.ReadAllText(...)` hay một thuật toán nặng vẫn chặn luồng nếu gọi trực tiếp trong coroutine; cần chọn API/kiến trúc bất đồng bộ phù hợp khi thật sự cần.
- **Không tự tồn tại mãi sau khi GameObject bị hủy**. Coroutine gắn với một `MonoBehaviour` và chịu ảnh hưởng vòng đời của nó.

Trong một trò chơi, coroutine phù hợp với **trình tự hành động** như “phát hiệu ứng → chờ → kích hoạt bước tiếp theo”. `Update` phù hợp với logic cần chạy mỗi frame và `FixedUpdate` phù hợp với nhiều logic điều khiển vật lý.

## 2. Bảng chọn điều kiện chờ

| Lệnh trong coroutine | Điều kiện tiếp tục | Thường dùng cho | Điểm dễ nhầm |
| --- | --- | --- | --- |
| `yield return null;` | Một frame tiếp theo. | Chia một chuỗi thành nhiều frame, chờ cập nhật trạng thái. | Không phải chờ một khoảng giây cố định. |
| `yield return new WaitForSeconds(t);` | Đủ khoảng `t` theo **thời gian game có scale**. | Cooldown, hiệu ứng, cửa tự đóng theo thời gian gameplay. | Bị ảnh hưởng bởi `Time.timeScale`; có thể dừng tiến triển khi game Pause với scale bằng 0. |
| `yield return new WaitForSecondsRealtime(t);` | Đủ khoảng `t` theo **thời gian thực không bị timeScale ảnh hưởng**. | Hộp thoại Pause, đếm ngược UI vẫn chạy khi game tạm dừng. | Vẫn phải chờ một frame để Unity tiếp tục; không cam kết đúng thời điểm tuyệt đối. |
| `yield return new WaitUntil(predicate);` | Hàm kiểm tra trả về `true`. | Chờ một cờ readiness hoặc điều kiện gameplay. | Nếu điều kiện không bao giờ đạt, coroutine có thể chờ vô hạn. |
| `yield return new WaitWhile(predicate);` | Hàm kiểm tra trả về `false`. | Chờ một tác vụ hoặc trạng thái “đang bận” kết thúc. | Nên có đường lỗi/timeout khi trạng thái có thể kẹt. |
| `yield return new WaitForFixedUpdate();` | Tới mốc cập nhật vật lý cố định tiếp theo. | Đồng bộ một phần logic với nhịp vật lý. | Không biến logic tùy ý thành cập nhật vật lý chuẩn. |
| `yield return new WaitForEndOfFrame();` | Tới gần cuối frame, sau khi camera và GUI đã render. | Công việc cần frame đã được dựng, chẳng hạn một số quy trình chụp ảnh màn hình. | Không nên đưa phép xử lý nặng vào mốc này. |
| `yield return StartCoroutine(OtherRoutine());` | Coroutine con hoàn tất. | Chạy các bước phụ thuộc theo thứ tự. | Gọi `StartCoroutine(OtherRoutine())` mà không yield thì không chờ nó kết thúc. |
| `yield return asyncOperation;` | Unity `AsyncOperation` hoàn tất. | `LoadSceneAsync` và tác vụ Unity hỗ trợ. | Hoàn tất tải scene chưa chắc dữ liệu/gameplay của scene đã sẵn sàng. |
| `yield return request.SendWebRequest();` | Yêu cầu mạng hoàn thành theo API Unity. | Tải cấu hình, hình ảnh hoặc dữ liệu từ máy chủ. | Hoàn thành không có nghĩa thành công; phải kiểm tra `request.result`. |

Các thời điểm chờ là một phần của lịch thực thi Unity. Nếu điều kiện đã đạt vào giữa frame, coroutine thường chỉ được tiếp tục ở vị trí phù hợp **trong lịch frame**, không chạy ngay theo kiểu ngắt tác vụ đang thực hiện.

## 3. Chờ một frame: yield return null

Lệnh sau tiếp tục coroutine ở **frame kế tiếp**:

```csharp
private IEnumerator EnableAfterOneFrame(GameObject target)
{
    // Thực hiện ở frame hiện tại.
    Debug.Log("Before yield.");

    yield return null;

    // Tiếp tục ở một frame sau.
    if (target != null)
        target.SetActive(true);
}
```

Đây là đoạn phương thức đặt **bên trong một lớp `MonoBehaviour`** có `using System.Collections;` và `using UnityEngine;`. Việc chờ một frame có ích khi cần để Unity xử lý thêm bước cập nhật, nhưng **không bảo đảm hệ thống khác đã ready**. Nếu đang chờ UI, tài nguyên hoặc service, nên dùng một tín hiệu trạng thái cụ thể thay vì suy đoán “chờ hai frame là đủ”.

Một vòng lặp theo frame hợp lệ:

```csharp
private IEnumerator MoveForDuration(Transform target, float duration)
{
    if (target == null || duration <= 0f)
        yield break;

    float elapsed = 0f;

    while (elapsed < duration && target != null)
    {
        float step = Mathf.Min(Time.deltaTime, duration - elapsed);
        target.position += Vector3.forward * step;
        elapsed += Time.deltaTime;

        yield return null;
    }
}
```

Trong ví dụ, đối tượng dịch chuyển theo trục Z thế giới với tốc độ minh họa **1 đơn vị thế giới/giây** (vì `step` tính bằng giây và độ dịch chuyển tương ứng cùng trị số). Phần `Mathf.Min` hạn chế bước cuối vượt quá thời lượng đặt ra. Đây là điều khiển `Transform` cho đối tượng không dùng Rigidbody động; đối với vật lý, xem mục 8.

**Không viết** `while (!isReady) { }` trên main thread để đợi service: vòng lặp này không yield, có thể khóa Unity khiến chính service cũng không có cơ hội cập nhật. Dùng `yield return null` bên trong vòng chờ và thêm điều kiện kết thúc khi cần.

## 4. Chờ thời gian gameplay: WaitForSeconds

`WaitForSeconds` dựa trên thời gian có scale bởi `Time.timeScale`:

```csharp
private IEnumerator CloseDoorLater(GameObject door)
{
    yield return new WaitForSeconds(3f);

    if (door != null)
        door.SetActive(false);
}
```

Nếu `Time.timeScale = 1` và trò chơi chạy bình thường, cửa đóng sau khoảng 3 giây gameplay. Nếu `Time.timeScale = 0.5f`, lượng thời gian game đi chậm bằng một nửa, nên thường phải mất **khoảng 6 giây thực** để hoàn thành 3 giây game. Nếu `Time.timeScale = 0`, chờ dựa trên scaled time thường không tiến triển cho tới khi game được tiếp tục.

Hai chi tiết kỹ thuật quan trọng:

1. `WaitForSeconds` bắt đầu tính chờ ở **cuối frame hiện tại**. Nếu frame ban đầu bất thường dài (chẳng hạn tải đồng bộ), mốc tính thời gian có thể muộn hơn lúc gọi lệnh.
2. Coroutine tiếp tục ở **frame đầu tiên sau khi khoảng chờ đã đạt**, không nhất thiết đúng chính xác ở thời điểm `t`. Vì vậy, `WaitForSeconds(1f)` không phải công cụ đo thời gian chính xác cao.

`Time.deltaTime` cũng bị ảnh hưởng bởi `timeScale`, trong khi `Time.unscaledDeltaTime` phản ánh thời gian frame không có hệ số scale. Chọn cùng một hệ thời gian cho **điều kiện chờ và logic di chuyển/cập nhật** để tránh hành vi mâu thuẫn.

### Mẫu cooldown theo thời gian game

```csharp
private bool canAttack = true;

public void TryAttack()
{
    if (!canAttack)
        return;

    canAttack = false;
    // Thực thi đòn đánh tại đây.
    StartCoroutine(ResetAttackAfterDelay());
}

private IEnumerator ResetAttackAfterDelay()
{
    yield return new WaitForSeconds(0.75f);
    canAttack = true;
}
```

Các phương thức này cần được đặt trong `MonoBehaviour`. Khi component hoặc scene bị hủy giữa cooldown, phải xác định state nào cần được khôi phục; nếu có ý định dùng lại component sau khi hủy coroutine, không để `canAttack` mắc kẹt ở `false`. Với cooldown nhiều mục tiêu hoặc cần lưu qua scene, một mốc thời gian/hợp đồng riêng có thể phù hợp hơn.

## 5. Chờ thời gian thực: WaitForSecondsRealtime

`WaitForSecondsRealtime` dựa trên **unscaled time**, hữu ích khi `Time.timeScale` bị thay đổi. Ví dụ một thông báo trong màn hình Pause cần tự ẩn sau 2 giây thực:

```csharp
private IEnumerator HidePauseHint(GameObject hint)
{
    if (hint == null)
        yield break;

    hint.SetActive(true);
    yield return new WaitForSecondsRealtime(2f);

    if (hint != null)
        hint.SetActive(false);
}
```

Với `Time.timeScale = 0`, nhiều hành vi phụ thuộc scaled time và các nhịp vật lý có thể ngừng, nhưng một coroutine dùng `WaitForSecondsRealtime` vẫn có thể tiếp tục khi Unity còn xử lý frame. Nếu ứng dụng bị đưa xuống nền hoặc hệ điều hành tạm dừng việc chạy, không nên giả định callback được gọi ngay đúng giây đã hẹn; nó chỉ có thể tiếp tục khi runtime thực sự được chạy lại.

| Nhu cầu | Lựa chọn phù hợp |
| --- | --- |
| Bom nổ sau 5 giây **thời gian gameplay**, chịu ảnh hưởng slow motion/pause | `WaitForSeconds(5f)` |
| Tooltip tự ẩn sau 5 giây **thực**, kể cả menu Pause | `WaitForSecondsRealtime(5f)` |
| Di chuyển bằng tốc độ theo thời gian game | `Time.deltaTime` |
| Hiệu ứng UI cần cập nhật theo thời gian thực bất kể pause | `Time.unscaledDeltaTime` hoặc hệ thống animation được đặt chế độ tương ứng |

**Không có “loại chờ tốt nhất” cho mọi tác vụ.** Hãy hỏi thời gian đó thuộc **thế giới trò chơi** hay **thời gian thực của người dùng** trước khi chọn API.

## 6. Chờ điều kiện: WaitUntil và WaitWhile

`WaitUntil` nhận một hàm `Func<bool>`; coroutine tiếp tục khi hàm trả về `true`. `WaitWhile` làm điều ngược lại: tiếp tục khi hàm trả về `false`.

```csharp
private bool inventoryReady;
private bool isPlayingIntro;

private IEnumerator EnterLevel()
{
    yield return new WaitUntil(() => inventoryReady);
    Debug.Log("Inventory đã sẵn sàng.");

    yield return new WaitWhile(() => isPlayingIntro);
    Debug.Log("Intro kết thúc, có thể bật input.");
}
```

Trong Unity, các predicate này được kiểm tra ở giai đoạn cập nhật frame (thông thường **sau `Update` và trước `LateUpdate`**). Chúng không hoạt động như signal được hệ điều hành đánh thức ngay khi biến đổi giá trị. Phải tránh đặt truy vấn nặng, tìm toàn scene hoặc cấp phát lớn trong predicate, vì nó có thể chạy nhiều lần.

**Ví dụ một nguy cơ thực tế:** `inventoryReady` không bao giờ đổi thành `true` nếu tải dữ liệu thất bại, và màn hình loading sẽ chờ vô hạn. Để chờ một điều kiện có thể lỗi, cần **timeout hoặc trạng thái Failed/Cancelled**.

### Chờ có timeout bằng unscaled time

```csharp
private IEnumerator WaitForService(
    System.Func<bool> isReady,
    float timeoutSeconds)
{
    float deadline =
        Time.realtimeSinceStartup + Mathf.Max(0f, timeoutSeconds);

    while (!isReady() && Time.realtimeSinceStartup < deadline)
        yield return null;

    if (isReady())
    {
        Debug.Log("[SERVICE_READY]", this);
    }
    else
    {
        Debug.LogWarning("[SERVICE_TIMEOUT]", this);
        // Chuyển sang màn hình lỗi hoặc phương án dự phòng.
    }
}
```

Đây là **phương thức bên trong `MonoBehaviour`**, có `using System.Collections;` và `using UnityEngine;`. `isReady` phải là predicate hợp lệ, nhẹ, không ném exception và được dùng trong khoảng đời của đối tượng liên quan. Thời gian chờ dựa trên `Time.realtimeSinceStartup` nên có thể hết hạn khi game đang Pause (nếu runtime vẫn xử lý frame).

Nếu một service có ba trạng thái `Loading`, `Ready`, `Failed`, nên kết thúc vòng chờ **ngay khi Failed** thay vì đợi đến timeout; kết quả thật của tác vụ luôn đáng tin hơn một cờ `bool` đơn lẻ.

## 7. Ví dụ chạy được: phòng thí nghiệm các điều kiện chờ

Tạo script `CoroutineWaitLab.cs` dưới đây và gắn vào một GameObject đang active trong scene. Các lệnh `[ContextMenu]` giúp thử từng loại chờ ngay từ Inspector khi đang Play, không phụ thuộc Input System mới hay cũ.

```csharp
using System.Collections;
using UnityEngine;

public sealed class CoroutineWaitLab : MonoBehaviour
{
    [SerializeField, Min(0.1f)]
    private float delaySeconds = 2f;

    [SerializeField, Min(0.1f)]
    private float maxWaitSeconds = 6f;

    private Coroutine activeRoutine;
    private bool readySignal;

    [ContextMenu("Run Scaled Delay")]
    private void StartScaledDelay()
    {
        StartNew(ScaledDelay());
    }

    [ContextMenu("Run Realtime Delay")]
    private void StartRealtimeDelay()
    {
        StartNew(RealtimeDelay());
    }

    [ContextMenu("Wait For Signal Or Timeout")]
    private void StartSignalWait()
    {
        readySignal = false;
        StartNew(WaitForSignalOrTimeout());
    }

    [ContextMenu("Send Ready Signal")]
    private void SendReadySignal()
    {
        readySignal = true;
        Debug.Log("[SIGNAL_SENT]", this);
    }

    [ContextMenu("Cancel Active Routine")]
    private void CancelActive()
    {
        if (activeRoutine == null)
            return;

        StopCoroutine(activeRoutine);
        activeRoutine = null;
        Debug.Log("[ROUTINE_CANCELLED]", this);
    }

    private void StartNew(IEnumerator routine)
    {
        // Ví dụ chỉ cho phép một thao tác đang chờ.
        CancelActive();
        activeRoutine = StartCoroutine(routine);
    }

    private IEnumerator ScaledDelay()
    {
        Debug.Log("[SCALED_START]", this);
        yield return new WaitForSeconds(delaySeconds);
        Debug.Log("[SCALED_DONE]", this);
        activeRoutine = null;
    }

    private IEnumerator RealtimeDelay()
    {
        Debug.Log("[REALTIME_START]", this);
        yield return new WaitForSecondsRealtime(delaySeconds);
        Debug.Log("[REALTIME_DONE]", this);
        activeRoutine = null;
    }

    private IEnumerator WaitForSignalOrTimeout()
    {
        Debug.Log("[WAIT_SIGNAL_START]", this);

        float deadline =
            Time.realtimeSinceStartup + maxWaitSeconds;

        while (!readySignal && Time.realtimeSinceStartup < deadline)
            yield return null;

        if (readySignal)
            Debug.Log("[WAIT_SIGNAL_READY]", this);
        else
            Debug.LogWarning("[WAIT_SIGNAL_TIMEOUT]", this);

        activeRoutine = null;
    }

    private void OnDisable()
    {
        // Chủ động hủy khi component bị disable.
        CancelActive();
    }
}
```

**Cách thử:**

1. Nhấn Play, chọn GameObject chứa `CoroutineWaitLab`, mở menu ngữ cảnh component và gọi **Run Scaled Delay**. Trong Console, quan sát `SCALED_START` rồi `SCALED_DONE`.
2. Gọi **Run Realtime Delay** và quan sát `REALTIME_START`/`REALTIME_DONE`. So sánh khi thay `Time.timeScale` sang 0 bằng một script thử nghiệm hoặc công cụ debug, rồi **khôi phục lại 1** khi kết thúc thử. Đừng giữ `timeScale = 0` sau khi kiểm tra.
3. Gọi **Wait For Signal Or Timeout**, sau đó gọi **Send Ready Signal** trước khi hết 6 giây. Kỳ vọng log `WAIT_SIGNAL_READY`.
4. Gọi lại **Wait For Signal Or Timeout** nhưng không gửi signal. Sau khoảng 6 giây unscaled time, kỳ vọng `WAIT_SIGNAL_TIMEOUT`.
5. Gọi một lệnh chờ rồi **Cancel Active Routine**. Log `ROUTINE_CANCELLED` xuất hiện và không có log hoàn thành của lần chờ đã hủy.
6. Thử disable component khi còn chờ. `OnDisable` chủ động dừng coroutine; khi bật lại component, ví dụ **không tự khởi động lại** coroutine cũ.

Ví dụ này ưu tiên khả năng quan sát hơn hiệu quả tối đa. `activeRoutine` được quản lý bởi duy nhất một script; nếu chuyển sang chạy nhiều tác vụ song song, mỗi tác vụ cần một handle hoặc cơ chế quản lý riêng.

## 8. Coroutine và nhịp vật lý, cuối frame

### WaitForFixedUpdate

`FixedUpdate` dùng nhịp thời gian cố định cho những hoạt động như cập nhật tương tác với `Rigidbody`. `WaitForFixedUpdate` cho phép một coroutine tiếp tục ở một mốc cập nhật cố định tiếp theo:

```csharp
private IEnumerator WaitForPhysicsTick()
{
    yield return new WaitForFixedUpdate();
    Debug.Log("Đã tới một mốc cập nhật vật lý.", this);
}
```

Không nên coi `WaitForFixedUpdate` là bảo đảm mô phỏng đã xong toàn bộ mọi bước vật lý theo thứ tự do bạn tự đoán. Nếu muốn tác động lực thường xuyên và ổn định lên `Rigidbody`, code trong `FixedUpdate()` là cách trực tiếp và dễ hiểu:

```csharp
private Rigidbody body;

private void Awake()
{
    body = GetComponent<Rigidbody>();
}

private void FixedUpdate()
{
    if (body != null)
        body.AddForce(Vector3.forward * 5f);
}
```

Đây là đoạn phương thức đặt trong một `MonoBehaviour` gắn cùng GameObject có `Rigidbody`; loại `ForceMode` mặc định là `Force`. Nếu `Time.timeScale = 0`, vòng cập nhật vật lý thông thường có thể không được chạy tiếp trong lúc Pause, nên coroutine đang chờ `WaitForFixedUpdate` có thể tạm ngừng.

### WaitForEndOfFrame

`WaitForEndOfFrame` được dùng khi cần làm việc sau khi Unity đã render camera và GUI trong frame, ví dụ một số quy trình chụp ảnh khung hình:

```csharp
private IEnumerator AfterFrameRendered()
{
    yield return new WaitForEndOfFrame();

    // Có thể bắt đầu thao tác cần khung hình đã render ở đây.
    // Tránh thực hiện phép xử lý ảnh nặng ngay trên main thread.
    Debug.Log("[END_OF_FRAME]", this);
}
```

Đây **không** phải cơ chế “chờ lâu hơn một frame” hay cách đồng bộ dữ liệu mạng. Thao tác đọc pixel từ GPU có thể gây đồng bộ CPU/GPU và giảm FPS; với bài toán ghi hình/đo hiệu năng, hãy kiểm thử trên thiết bị đích và chọn API phù hợp. Trong một số hoàn cảnh Editor, việc đổi cửa sổ Game/Scene cũng có thể ảnh hưởng cách coroutine `WaitForEndOfFrame` được tiếp tục.

## 9. Chờ coroutine khác và phối hợp các bước

Xét một chuỗi: hiển thị thông báo → chờ animation → cho phép mở cửa.

```csharp
private IEnumerator OpenGateSequence()
{
    Debug.Log("Hiện thông báo...", this);

    // Chờ coroutine con hoàn tất.
    yield return StartCoroutine(PlayIntro());

    Debug.Log("Intro xong, mở cổng.", this);
}

private IEnumerator PlayIntro()
{
    // Minh họa thời gian; trong game thật có thể chờ trạng thái Animator.
    yield return new WaitForSeconds(1.5f);
}
```

Nếu thay bằng:

```csharp
StartCoroutine(PlayIntro());
Debug.Log("Mở cổng ngay.");
```

thì hai thao tác không còn quan hệ **đợi hoàn tất**, vì `StartCoroutine` chỉ khởi chạy coroutine và trả về handle. Cả hai vẫn chạy trên main thread theo lịch Unity; đây là **xen kẽ các chuỗi thao tác**, không phải song song trên hai CPU thread.

Với công việc độc lập, có thể khởi chạy nhiều coroutine và dùng **cờ hoàn tất** hoặc coordinator để chờ cả nhóm. Hãy thiết kế rõ trường hợp một tác vụ thất bại/hủy: nếu chỉ đếm số coroutine thành công mà không nhận trạng thái lỗi, hệ thống dễ mắc kẹt.

## 10. Chờ AsyncOperation khi chuyển scene

`SceneManager.LoadSceneAsync` trả về một `AsyncOperation`. Có thể `yield return` trực tiếp thao tác này để Unity tiếp tục coroutine sau khi tải hoàn tất:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class PersistentSceneLoader : MonoBehaviour
{
    [SerializeField] private string targetScene = "Level01";
    private bool isLoading;
    public float CurrentLoadProgress { get; private set; }

    private void Awake()
    {
        // Script này phải nằm trên ROOT GameObject của scene Bootstrap.
        DontDestroyOnLoad(gameObject);
    }

    [ContextMenu("Load Target Scene")]
    private void RequestLoad()
    {
        if (!isLoading)
            StartCoroutine(LoadTargetScene());
    }

    private IEnumerator LoadTargetScene()
    {
        isLoading = true;
        CurrentLoadProgress = 0f;

        if (!Application.CanStreamedLevelBeLoaded(targetScene))
        {
            Debug.LogError(
                "[SCENE_NOT_IN_BUILD] " + targetScene, this);
            isLoading = false;
            yield break;
        }

        AsyncOperation operation = SceneManager.LoadSceneAsync(
            targetScene, LoadSceneMode.Single);

        if (operation == null)
        {
            Debug.LogError("[SCENE_LOAD_FAILED] " + targetScene, this);
            isLoading = false;
            yield break;
        }

        // Unity xử lý việc nạp; vòng chờ không khóa main thread.
        while (!operation.isDone)
        {
            CurrentLoadProgress =
                Mathf.Clamp01(operation.progress / 0.9f);

            // UI có thể đọc CurrentLoadProgress để cập nhật thanh tải.
            // Không ghi log mỗi frame trong bản phát hành.
            yield return null;
        }

        CurrentLoadProgress = 1f;
        isLoading = false;
        Debug.Log("[SCENE_LOAD_DONE] " + targetScene, this);
    }
}
```

Trong ví dụ, thuộc tính chỉ đọc `CurrentLoadProgress` cung cấp tiến trình ước lượng từ 0 đến 1 để một component UI có thể lấy và hiển thị. Đây là tiến trình **tải scene**, không đại diện cho mọi bước chuẩn bị gameplay. Phải thêm scene `Level01` vào danh sách scene của build. `PersistentSceneLoader` nằm trên **root GameObject** ở scene khởi động và tồn tại sau khi chuyển scene; nếu script nằm trong scene đang bị unload mà không được giữ lại, coroutine có thể bị dừng trước khi thực thi những dòng sau khi load.

**Một số điểm cần hiểu đúng:**

- `operation.isDone` báo tác vụ tải scene kết thúc, nhưng những hệ thống bất đồng bộ khác trong scene mới có thể vẫn cần khởi tạo. Hãy chờ trạng thái `SceneReady`/`GameplayReady` riêng nếu gameplay phụ thuộc chúng.
- Khi dùng `operation.allowSceneActivation = false`, tiến trình tải scene thường dừng ở khoảng **0,9** để chờ cho phép kích hoạt. Khi đó `isDone` vẫn `false`; cần đặt `allowSceneActivation = true` ở đúng bước, nếu không coroutine sẽ không hoàn tất.
- `LoadSceneMode.Single` thay scene hiện tại; `LoadSceneMode.Additive` cho phép giữ scene khác. Với additive, cần xác định scene active, đối tượng nào tồn tại, lúc nào unload và cách quản lý tài nguyên.
- Nên có giao diện lỗi hoặc cơ chế phục hồi nếu scene không tồn tại/tác vụ bị hủy; tránh để màn hình loading cứ quay mà không có tín hiệu thất bại.

Ví dụ trên được giới hạn ở **một loader trong scene Bootstrap**. Khi dự án có khả năng mở lại scene khởi động, cần chống tạo nhiều loader `DontDestroyOnLoad` trùng nhau.

## 11. Chờ yêu cầu mạng: hoàn tất khác với thành công

`UnityWebRequest.SendWebRequest()` trả về một `UnityWebRequestAsyncOperation` có thể yield:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.Networking;

public class RemoteConfigLoader : MonoBehaviour
{
    public IEnumerator DownloadConfig(string url)
    {
        // Chỉ gọi khi url đã được cấu hình/kiểm tra phù hợp.
        using (UnityWebRequest request = UnityWebRequest.Get(url))
        {
            request.timeout = 10;
            yield return request.SendWebRequest();

            if (request.result != UnityWebRequest.Result.Success)
            {
                Debug.LogWarning(
                    "[CONFIG_DOWNLOAD_FAILED] result="
                    + request.result
                    + " httpStatus=" + request.responseCode, this);
                yield break;
            }

            string jsonText = request.downloadHandler.text;
            Debug.Log(
                "[CONFIG_DOWNLOADED] length=" + jsonText.Length, this);
            // Còn cần xác thực schema/dữ liệu trước khi công bố Ready.
        }
    }
}
```

Khi gọi coroutine này, URL và quyền truy cập phải do hệ thống của trò chơi cung cấp. Không ghi toàn bộ URL có token/query bí mật, nội dung phản hồi cá nhân hoặc credential vào log. `request.timeout` đặt giới hạn timeout theo API, nhưng ứng dụng vẫn cần chính sách retry, hủy và xử lý mã HTTP thích hợp.

**Quan trọng:** coroutine tiếp tục sau `yield return request.SendWebRequest()` khi thao tác hoàn tất **kể cả khi mạng lỗi**. Muốn xác định thành công phải kiểm tra `request.result`, `responseCode` (khi phù hợp) và xác thực dữ liệu nhận được. Đừng coi mọi thất bại HTTP đều là exception C# được `try/catch` tự động bắt.

## 12. Vòng đời, StopCoroutine và hủy đúng cách

Coroutine là công việc có vòng đời. Sau khi bắt đầu bằng `StartCoroutine`, nó có thể:

- **Tự hoàn thành:** chạy đến cuối iterator hoặc `yield break`.
- **Bị hủy chủ động:** qua `StopCoroutine` hoặc `StopAllCoroutines` trên `MonoBehaviour` sở hữu nó.
- **Bị Unity dừng theo vòng đời:** ví dụ khi GameObject chứa component bị `SetActive(false)` hoặc bị `Destroy`.

Điểm rất dễ nhầm: đặt `someBehaviour.enabled = false` **không tự động dừng tất cả coroutine đã được khởi chạy trên component đó**. Nếu logic cần dừng khi component bị vô hiệu hóa, hãy chủ động hủy trong `OnDisable`, như `CoroutineWaitLab` ở mục 7.

### Chọn cách hủy

```csharp
private Coroutine current;

public void Begin()
{
    if (current != null)
        StopCoroutine(current);

    current = StartCoroutine(DoSomething());
}

public void Cancel()
{
    if (current == null)
        return;

    StopCoroutine(current);
    current = null;
}

private IEnumerator DoSomething()
{
    yield return new WaitForSeconds(1f);
    current = null;
}
```

Đây là các phương thức đặt **trong một `MonoBehaviour`** có `using System.Collections;` và `using UnityEngine;`. Handle `Coroutine` cho phép hủy đúng thao tác đã lưu. `StopAllCoroutines()` chỉ dừng các coroutine chạy trên **MonoBehaviour đó**, không phải mọi coroutine trên toàn trò chơi. Nếu có nhiều thao tác độc lập (tải scene, animation, timeout), đừng dùng `StopAllCoroutines` tùy tiện khi chỉ muốn hủy một trong số chúng.

**Lưu ý kỹ thuật:** Unity có nhiều overload `StopCoroutine` (string, `IEnumerator`, `Coroutine`); hãy thống nhất cách khởi chạy và cách dừng. Mẫu lưu handle `Coroutine` giúp tránh nhầm iterator khác hoặc tên hàm.

### Scene reload và đối tượng bị hủy

Một coroutine giữ tham chiếu tới `Transform`/`GameObject` có thể đang chờ khi scene bị unload. Nếu owner bị hủy, Unity sẽ dừng coroutine của owner; nếu owner dùng `DontDestroyOnLoad` nhưng target thuộc scene cũ bị hủy, coroutine vẫn có thể tiếp tục và phải **kiểm tra target hợp lệ** trước khi thao tác.

Với tác vụ tải tài nguyên hoặc mạng, dừng coroutine không có nghĩa mọi tác vụ nền đã được hủy theo ý muốn. Tùy API, hãy xem xét cơ chế **Abort/Cancel/Dispose** riêng và kiểm soát callback đến muộn. Ví dụ hủy coroutine network cần quản lý `UnityWebRequest` đúng vòng đời, không chỉ ẩn UI.

## 13. Exception, retry và điều kiện kết thúc

Coroutine là iterator, nên `try/catch` bọc **mỗi lời gọi `StartCoroutine`** không bảo đảm bắt exception phát sinh **sau một lần yield**. Unity sẽ ghi nhận exception theo vòng đời của coroutine; code điều phối không nên coi việc có handle là bằng chứng tác vụ đã thành công.

Ngoài ra, C# không cho đặt `yield return` trong một khối `try` có `catch` tương ứng. Vì vậy, khi cần xử lý exception, hãy thiết kế từng bước có ranh giới rõ hoặc đưa thao tác có thể lỗi vào **hàm đồng bộ** có `try/catch` và trả về kết quả:

```csharp
private bool TryParseLevel(string source, out int level)
{
    try
    {
        level = int.Parse(source);
        return true;
    }
    catch (System.FormatException)
    {
        level = 0;
        return false;
    }
    catch (System.OverflowException)
    {
        level = 0;
        return false;
    }
}

private IEnumerator ReadLevelAfterDelay(string text)
{
    yield return new WaitForSecondsRealtime(0.5f);

    if (!TryParseLevel(text, out int level))
    {
        Debug.LogError("[LEVEL_PARSE_FAILED]", this);
        yield break;
    }

    Debug.Log("[LEVEL_READY] level=" + level, this);
}
```

Khi hành vi kéo dài qua nhiều frame, nên xác định rõ các đường **Success**, **Failed**, **Cancelled** và **TimedOut**. Một coroutine tải dữ liệu bắt buộc không nên chỉ có `yield return new WaitUntil(() => ready)` rồi mặc định mọi thứ đã ổn. Với retry, cần giới hạn số lần, có khoảng cách giữa các lần thử, tránh thực hiện lại thao tác không an toàn (ví dụ ghi giao dịch hai lần), và bảo đảm không để nhiều coroutine trùng nhiệm vụ.

### Checklist của một coroutine tin cậy

| Câu hỏi | Ví dụ giải pháp |
| --- | --- |
| Khi nào bắt đầu? | Khi người chơi nhấn nút, khi scene load xong hoặc khi service công bố Ready. |
| Điều kiện chờ phụ thuộc gameplay hay thời gian thực? | `WaitForSeconds` hoặc `WaitForSecondsRealtime` theo ý định thiết kế. |
| Có thể chờ mãi không? | Timeout, tín hiệu thất bại, nút hủy hoặc state machine. |
| Ai sở hữu công việc? | Một `MonoBehaviour`/coordinator có vòng đời rõ ràng. |
| Nếu gọi lại hai lần? | Bỏ qua, hủy thao tác cũ hoặc chạy song song có kiểm soát. |
| Nếu đổi scene hoặc target bị destroy? | Hủy, kiểm tra reference và dọn handler/tài nguyên. |
| Hoàn tất có đồng nghĩa thành công? | Kiểm tra kết quả HTTP, file, asset và readiness thực tế. |
| Có phụ thuộc API Unity từ thread nền? | Giữ thao tác Unity trên main thread; dùng API async phù hợp khi xử lý nặng. |

## 14. Coroutine so với Update, Invoke và async/await

| Công cụ | Hợp với | Giới hạn/điều kiện |
| --- | --- | --- |
| `Update()` | Điều khiển và kiểm tra trạng thái mỗi frame, ví dụ input và di chuyển không vật lý. | Không nên nhồi nhiều state/timer không liên quan vào một hàm quá lớn. |
| `FixedUpdate()` | Tương tác vật lý, lực và cập nhật theo fixed timestep. | Số lần gọi mỗi frame không cố định; có thể không chạy khi game Pause. |
| `Invoke(nameof(Action), delay)` | Gọi một phương thức không tham số sau một thời gian scaled đơn giản. | Khó mô tả chuỗi nhiều bước và chờ điều kiện phức tạp. |
| **Coroutine** | Chuỗi hành động nhiều frame, chờ thời gian/điều kiện hoặc Unity async operation. | Không xử lý tác vụ CPU nặng trên thread nền; cần quản lý hủy và lỗi. |
| C# `async/await` | Tác vụ trả về `Task` hoặc API awaitable phù hợp, có kết quả/hủy/exception theo mô hình tương ứng. | Phải hiểu synchronization context, Unity main thread và hỗ trợ API của phiên bản Unity. |

Coroutine và `async/await` đều giúp biểu diễn luồng bất đồng bộ, nhưng **không thể thay thế cơ học cho nhau**. Ví dụ `Task.Run` có thể chạy công việc C# thuần ở background thread, nhưng phần lớn thao tác `Transform`, `GameObject`, `SceneManager` hoặc UI Unity cần thực hiện trên main thread. Còn coroutine vẫn ở main thread nên phù hợp với chuỗi nhiều frame sử dụng API Unity.

Nếu cần một bộ đếm thời gian đơn giản theo frame và có thể tạm dừng/khôi phục tùy ý, biến tích lũy trong `Update` cũng có thể rõ ràng hơn coroutine. Đừng sử dụng coroutine cho mọi hành vi chỉ vì cú pháp dễ đọc.

## 15. Hiệu năng và bộ nhớ khi dùng nhiều coroutine

Coroutine có chi phí quản lý bộ liệt kê và các đối tượng chờ. Một vài coroutine cho UI, gameplay và loading thường là cách triển khai hợp lý; nhưng tạo hàng nghìn coroutine mỗi frame cho cùng một phép kiểm tra có thể gây cấp phát bộ nhớ, áp lực garbage collector và khó quản lý vòng đời.

- **Không khởi động mới mỗi frame** nếu coroutine trước chưa xong. Ví dụ đặt `StartCoroutine(WaitAndAttack())` trong `Update()` không có guard có thể tạo hàng trăm bản đang chờ và gây nhiều đòn đánh sau đó.
- **Cache điều kiện/tài nguyên nếu cần**, nhưng không tối ưu mù quáng: `new WaitForSeconds(1f)` mỗi lần bắt đầu thao tác không nhất thiết là vấn đề. Chỉ cân nhắc tái sử dụng khi khoảng chờ bất biến và dữ liệu đo từ Profiler cho thấy có chi phí đáng kể.
- **Không chạy thuật toán nặng giữa hai `yield`**. Nếu một bước tính đường đi hoặc giải mã dữ liệu mất nhiều thời gian, việc đặt nó trong coroutine không làm nó tự chạy trên worker thread.
- **Predicate WaitUntil/WaitWhile cần nhẹ**. Tránh `FindObjectsOfType` hoặc duyệt toàn bộ scene mỗi frame chỉ để xác định một service đã sẵn sàng.
- **Đo trên Player thật**. Editor Profiler hữu ích để điều tra, nhưng hiệu năng, tốc độ tải scene/asset, mạng, bộ nhớ và GC trên điện thoại/console/web có thể khác máy phát triển.

Nếu trình tự tải có nhiều bước, log thời gian bắt đầu/kết thúc các pha theo **unscaled time** hoặc công cụ profiling phù hợp để phân biệt thời gian chờ mạng, xử lý CPU, tải scene và khởi tạo gameplay.

## 16. Bài thực hành tích hợp

**Tình huống:** trò chơi có một màn hình `MainMenu`, một scene `Level01`, một hộp thông báo khi Pause và một hệ thống tải dữ liệu cấp độ. Người học phải chọn điều kiện chờ đúng thay vì chỉ cố chạy cho hết mã.

**Chuẩn bị:** một dự án Unity có scene thử nghiệm, GameObject chứa `CoroutineWaitLab` ở mục 7 và scene `Level01` đã lưu (nếu thử tải scene). Không yêu cầu package ngoài.

### Phần A — So sánh thời gian có/không có scale

1. Mở scene chứa `CoroutineWaitLab`, nhấn Play, chọn **Run Scaled Delay**. Ghi thời gian thực ước lượng từ lúc bắt đầu tới khi có `SCALED_DONE`.
2. Thử lại với `Time.timeScale = 0.5f`. Dự đoán thời gian thực cho `delaySeconds = 2`.
3. Chạy **Run Realtime Delay** với cùng cấu hình `timeScale = 0.5f`. So sánh hai kết quả.
4. Thử `Time.timeScale = 0` để thấy `WaitForSeconds` không hoàn tất trong lúc Pause còn `WaitForSecondsRealtime` vẫn có thể hoàn tất. Khôi phục `Time.timeScale = 1`.

### Phần B — Chờ tín hiệu và timeout

1. Gọi **Wait For Signal Or Timeout**, sau 2 giây thực gọi **Send Ready Signal**. Kỳ vọng `WAIT_SIGNAL_READY` và không thấy timeout.
2. Gọi lại, không phát tín hiệu. Kỳ vọng `WAIT_SIGNAL_TIMEOUT` sau `maxWaitSeconds`.
3. Gọi lại, chọn **Cancel Active Routine** trước khi hết hạn. Xác nhận không có log ready/timeout từ lần chờ đã hủy.
4. Giải thích vì sao `WaitUntil(() => readySignal)` mà không có đường thất bại có thể gây màn hình loading vô hạn.

### Phần C — Chờ scene và readiness

1. Tạo scene `Bootstrap` và `Level01`, thêm cả hai vào danh sách build. Gắn `PersistentSceneLoader` lên một root GameObject thuộc `Bootstrap`; đặt `Target Scene = Level01`.
2. Play từ `Bootstrap`, gọi **Load Target Scene**. Quan sát rằng Unity vẫn cập nhật frame khi tải scene; đối tượng loader tồn tại sau khi scene mới được mở.
3. Tạo một component `LevelInstaller` ở `Level01` mô phỏng việc chuẩn bị trong 1 giây, sau đó đặt cờ `SceneReady`. Ghi nhận rằng log `SCENE_LOAD_DONE` và cờ `SceneReady` không nhất thiết xuất hiện cùng thời điểm.
4. Thảo luận cách điều phối để chỉ bật input sau `SceneReady`, đồng thời có đường lỗi nếu level installer thất bại.

**Dữ kiện và kết quả dự kiến:**

| Thử nghiệm | Dự kiến |
| --- | --- |
| Scaled delay = 2 s, `timeScale = 1` | Khoảng 2 s thời gian thực, cộng độ lệch do ranh giới frame. |
| Scaled delay = 2 s, `timeScale = 0.5` | Khoảng 4 s thời gian thực, cộng độ lệch frame. |
| Realtime delay = 2 s, `timeScale = 0.5` | Khoảng 2 s thời gian thực, ít chịu ảnh hưởng `timeScale`. |
| Scaled delay, `timeScale = 0` | Không hoàn tất chừng nào scaled time vẫn đứng yên. |
| Wait for signal, tín hiệu đến trước timeout | `WAIT_SIGNAL_READY`. |
| Wait for signal, không có tín hiệu | `WAIT_SIGNAL_TIMEOUT`. |
| Cancel coroutine trước khi hoàn tất | Không có callback hoàn thành từ lần chờ đã dừng. |
| Load scene async thành công | Tác vụ nạp hoàn thành, nhưng gameplay chỉ ready sau bước cài đặt riêng. |

Kết quả thời gian là **ước lượng theo frame**, không phải đồng hồ đo chính xác. Trên thiết bị đích, thời gian mỗi frame và việc ứng dụng chuyển nền có thể thay đổi kết quả. Trong bài thực hành, đừng gây lỗi bằng cách cố tình khóa main thread, ghi/đọc tệp quá lớn hoặc tải lặp vô hạn để thử “async”.

## 17. Lỗi phổ biến và cách chẩn đoán

| Biểu hiện | Nguyên nhân thường gặp | Cách kiểm tra/sửa |
| --- | --- | --- |
| Coroutine không hoàn tất khi Pause | Dùng `WaitForSeconds` trong lúc `timeScale = 0`. | Chọn `WaitForSecondsRealtime` nếu muốn chờ theo thời gian thực. |
| Animation/loading vẫn chạy dù đã dừng component | Đặt `enabled = false` nhưng không chủ động dừng coroutine. | Gọi `StopCoroutine` trong `OnDisable` khi đó là hành vi mong muốn. |
| Hàng loạt sự kiện cùng phát sau một khoảng delay | Khởi chạy coroutine mới mỗi frame, không có guard. | Lưu handle/cờ đang chạy, quyết định cơ chế gọi lặp. |
| Scene load xong nhưng player chưa dùng được | Nhầm `AsyncOperation.isDone` với readiness của scene. | Đợi `SceneReady`/`GameplayReady` riêng. |
| Thanh loading đứng ở 90% | `allowSceneActivation = false` chưa được bật lại. | Chọn đúng thời điểm `allowSceneActivation = true`. |
| Chờ một trạng thái mãi mãi | `WaitUntil` không có timeout/đường Failed. | Xác định điều kiện thành công, lỗi và hủy. |
| Game giật khi chạy “async” | Gọi phép tính hoặc I/O đồng bộ nặng trong coroutine. | Chia nhỏ tác vụ, chọn API bất đồng bộ thật hoặc worker thread cho C# thuần. |
| Log mạng báo “đã tải xong” nhưng dữ liệu lỗi | Chỉ chờ `SendWebRequest`, không kiểm tra `request.result`/dữ liệu. | Phân biệt completion, success và valid data. |
| Coroutine tiếp tục thao tác lên GameObject đã bị hủy | Owner persistent, còn target thuộc scene cũ. | Kiểm tra reference và hủy/rebind sau scene transition. |
| Hiệu ứng chậm/nhanh khi thay `timeScale` | Dùng time scale không đúng yêu cầu. | Xác định thời gian gameplay hay realtime cho từng tính năng. |

## 18. Tự kiểm tra kiến thức

Hãy tự trả lời trước khi xem phần đối chiếu:

1. Vì sao một coroutine có `yield return null` không chạy trong background thread?
2. `WaitForSeconds(3f)` khác `WaitForSecondsRealtime(3f)` thế nào nếu `Time.timeScale = 0`?
3. Một coroutine đang chờ `WaitUntil(() => ready)` có tự nhận biết service đã lỗi không? Cần bổ sung gì?
4. Tại sao `StartCoroutine(LoadData())` rồi gọi ngay `UseData()` có thể đọc dữ liệu chưa sẵn sàng?
5. Với hai lời gọi `StartCoroutine` và `StopCoroutine`, tại sao nên lưu handle `Coroutine`?
6. Khi một `MonoBehaviour` bị đặt `enabled = false`, coroutine đang chạy có tự dừng hoàn toàn không?
7. Muốn xử lý tác động lực lên `Rigidbody` ở nhịp vật lý, nên ưu tiên `FixedUpdate` hay một coroutine chạy `yield return null`?
8. `LoadSceneAsync` có `isDone = true` có chứng minh màn chơi đã tải xong dữ liệu từ mạng và sẵn sàng bật input không?
9. Nếu `UnityWebRequest.SendWebRequest` đã hoàn tất nhưng `request.result` là lỗi, tại sao vẫn cần xử lý đường Failed?
10. Một phép tính C# mất 300 ms đặt trước `yield return null` trong coroutine sẽ ảnh hưởng frame hiện tại thế nào?

**Gợi ý đối chiếu:**

1. Coroutine vẫn được Unity gọi tiếp trong lịch cập nhật trên main thread; `yield` chỉ tạm dừng iterator qua nhiều frame, không tạo thread.
2. Scaled wait có thể đứng khi thời gian game không tiến; realtime wait tiếp tục dựa trên thời gian không có scale, nếu runtime vẫn xử lý frame.
3. Không. Cần tín hiệu `Failed`/`Cancelled` hoặc timeout, và kết thúc đúng khi trạng thái cuối đã được xác định.
4. `StartCoroutine` khởi chạy tác vụ nhưng không đợi hoàn tất; muốn chờ, dùng `yield return StartCoroutine(LoadData())` hoặc một hợp đồng ready rõ ràng.
5. Handle giúp dừng **đúng lần chạy** và tránh lẫn với các coroutine khác hoặc overload bằng string/iterator.
6. Không tự động chỉ vì disable `MonoBehaviour`; chủ động dừng trong `OnDisable` nếu muốn. GameObject bị inactive hoặc owner bị destroy có cơ chế dừng riêng.
7. **`FixedUpdate`** cho hoạt động vật lý lặp lại theo fixed timestep. Coroutine `yield return null` đi theo frame thường.
8. Không. `isDone` chỉ phản ánh tác vụ nạp scene tương ứng; những service, asset hoặc tác vụ mạng của scene cần readiness riêng.
9. Hoàn tất và thành công là hai kết quả khác nhau; phải kiểm tra trạng thái/mã HTTP và xác thực dữ liệu trước khi sử dụng.
10. Phép tính 300 ms vẫn chạy trên main thread và có thể làm đứng hình khoảng thời gian tương ứng; `yield` sau đó không xóa được độ trễ đã gây ra.

**Nguyên tắc cốt lõi:** trước mỗi `yield return`, hãy xác định **đang chờ cái gì, dùng đồng hồ thời gian nào, ai có thể hủy và làm sao biết thành công hay thất bại**. Chọn đúng điều kiện chờ giúp scene, GameObject, UI, âm thanh và tài nguyên hoạt động đúng vòng đời, đồng thời giảm lỗi hiệu năng và lỗi tải dữ liệu khi trò chơi Unity chạy trên thiết bị đích.
