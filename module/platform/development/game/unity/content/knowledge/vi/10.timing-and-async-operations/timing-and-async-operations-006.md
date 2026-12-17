# Kết hợp async await và cơ chế bất đồng bộ được phiên bản hỗ trợ

Trong game **Unity**, một thao tác có thể mất nhiều frame: chờ hiệu ứng kết thúc, tải scene, tải nội dung từ mạng, đọc dữ liệu trò chơi hoặc xử lý một phép tính lớn. Nếu đặt tất cả vào một phương thức chạy đồng bộ trên **main thread**, Unity có thể không kịp cập nhật hình ảnh, âm thanh, input và UI trong khung hình đó. C# cung cấp `async`/`await` để viết luồng xử lý bất đồng bộ dễ đọc, nhưng Unity còn có **coroutine**, **`AsyncOperation`**, và ở các phiên bản mới là **`UnityEngine.Awaitable`**.

Các công cụ này không hoàn toàn thay thế nhau. Cách kết hợp đúng phụ thuộc vào **phiên bản Unity**, API đang gọi, nền tảng build và vòng đời `MonoBehaviour`. Một `await` không tự đưa công việc sang thread khác; `StartCoroutine` cũng không tự chạy tác vụ trên thread nền. Mục tiêu của bài học là chọn đúng cơ chế cho từng loại công việc, tránh chặn frame, quản lý lỗi và hủy đúng lúc, đồng thời kiểm tra hoạt động trên thiết bị đích.

## 1. Phân biệt bất đồng bộ, song song và không chặn main thread

Ba khái niệm thường bị nhầm:

- **Bất đồng bộ (*asynchronous*)**: bắt đầu thao tác, cho chương trình tiếp tục công việc khác và xử lý kết quả khi thao tác hoàn tất. Ví dụ chờ một `AsyncOperation` tải scene.
- **Song song (*parallel*)**: nhiều phần việc thực sự tiến hành đồng thời trên các lõi/luồng xử lý thích hợp. Ví dụ một phép tính thuần C# chạy trên thread pool trong môi trường hỗ trợ.
- **Không chặn main thread (*non-blocking*)**: không giữ main thread bận chờ hoặc tính toán lâu. Một phương thức `async` vẫn có thể chặn main thread **trước `await` đầu tiên** hoặc sau khi tiếp tục nếu đoạn C# thực hiện phép tính nặng.

Ví dụ không hợp lý:

```csharp
// Dù chữ ký có async, vòng lặp vẫn chạy đồng bộ
// cho đến khi gặp một điểm await chưa hoàn tất.
private async System.Threading.Tasks.Task CalculateAsync()
{
    long sum = 0;

    for (int i = 0; i < 100_000_000; i++)
    {
        sum += i; // Có thể chiếm nhiều thời gian trên main thread.
    }

    await System.Threading.Tasks.Task.Yield();
}
```

Đặt `await Task.Yield()` **sau** vòng lặp không giúp vòng lặp chạy nền. Ngược lại, một thao tác I/O bất đồng bộ có thể trả quyền cho main thread mà không cần tạo thread mới. **Bất đồng bộ là cách tổ chức tiến trình; song song là cách triển khai tính toán.**

### 1.1. Frame time quyết định mức độ nhạy cảm

Ở mục tiêu 60 FPS, ngân sách trung bình cho mỗi khung hình vào khoảng:

```text
1000 ms / 60 FPS ≈ 16,67 ms/frame
1000 ms / 30 FPS ≈ 33,33 ms/frame
```

Nếu một lệnh chờ mạng đồng bộ giữ main thread 300 ms, nhiều frame có thể bị bỏ lỡ. Tuy nhiên, dùng `await` không đảm bảo đạt 60 FPS: khi thao tác hoàn tất, phần callback khởi tạo GameObject, giải nén dữ liệu hoặc cập nhật UI vẫn có thể gây spike. Vì vậy, cần đo bằng **Unity Profiler** trên build đại diện thay vì suy từ cú pháp.

## 2. Bản đồ cơ chế bất đồng bộ trong Unity

| Cơ chế | Dùng cho tình huống điển hình | Chạy ở đâu? | Điểm cần lưu ý |
| --- | --- | --- | --- |
| `Update` + bộ đếm thời gian | Timer gameplay, state machine đơn giản, thay đổi liên tục theo frame | Main thread | Cần tự lưu trạng thái và phân biệt scaled/unscaled time |
| Coroutine + `yield return` | Chờ số giây, frame, điều kiện, chuyển động theo frame | Phần C# của coroutine thường chạy trên main thread | `yield` không tự tạo thread nền; quản lý `StopCoroutine` và vòng đời component |
| `AsyncOperation` | `SceneManager.LoadSceneAsync`, unload scene và một số thao tác engine | Engine quản lý operation; phần quan sát C# trên main thread | `progress`, `isDone`, `allowSceneActivation`; không có hủy tổng quát cho mọi operation |
| C# `Task` và `async`/`await` | API .NET bất đồng bộ, chờ nhiều công việc, trả kết quả có kiểu, xử lý lỗi | Phụ thuộc API và context; không mặc định tạo thread | Cần quan sát exception, kiểm soát cancellation và main-thread access |
| `UnityEngine.Awaitable` | Tác vụ async tích hợp Unity trên phiên bản hỗ trợ | Có API điều phối về main/background thread | API và overload phụ thuộc phiên bản; đối tượng Awaitable có cơ chế pooling |
| `Task.Run` | Tính toán C# thuần túy trên thread pool nếu nền tảng cho phép | Thread pool trong môi trường có hỗ trợ | Không chạm Unity scene API từ worker; không giả định WebGL có thread như desktop |
| Unity Job System/Burst | Tính toán số lượng lớn theo dữ liệu, có yêu cầu hiệu năng | Job workers khi cấu hình/nền tảng hỗ trợ | Dùng `NativeArray`/ràng buộc riêng; không thay thế trực tiếp `await` hay coroutine |
| API từ package như UniTask | Workflow Unity async theo thư viện bổ sung | Theo scheduler/player loop của package | **Không phải API lõi có sẵn ở mọi project**; phải xác nhận package và phiên bản |

Điểm chọn lựa quan trọng là **API gốc trả về kiểu nào**: `IEnumerator`, `AsyncOperation`, `Task<T>` hay `Awaitable<T>`? Mỗi kiểu có cách chờ, xử lý kết quả và hủy riêng. Không dùng `await` tùy ý lên một đối tượng chỉ vì có chữ “Async” trong tên hàm.

### 2.1. Kiểm tra khả năng hỗ trợ theo phiên bản

Unity có nhiều nhánh Editor, mức tương thích .NET/C# và backend như Mono hoặc IL2CPP. Cần kiểm tra **phiên bản Unity thực tế của project**, API profile và mục tiêu build trước khi chọn ví dụ:

| Phạm vi phiên bản/cấu hình | Lựa chọn thường dùng | Cần xác nhận |
| --- | --- | --- |
| Dự án cũ không có `UnityEngine.Awaitable` | Coroutine, `AsyncOperation`, `Task`/`async` nếu API .NET/C# của dự án cho phép | Version Unity, scripting runtime/API compatibility level, trình biên dịch C# |
| Unity 2023.1 trở lên với API Awaitable phù hợp | Có thể dùng thêm `UnityEngine.Awaitable` và các phương thức chờ frame/thread của Unity | Signature cụ thể trong tài liệu đúng phiên bản, hỗ trợ nền tảng |
| Unity 6 và các nhánh hiện đại có Awaitable | Có thể dùng các API Unity trả về hoặc tương thích `Awaitable` | Quy tắc pooling, cancellation, threading, thay đổi API giữa phiên bản |
| Unity có package async ngoài | Theo API của package, ví dụ UniTask | Gói đã được cài, cấu hình asmdef, version package và Unity hỗ trợ |

**Ví dụ tài liệu cho Unity 6 không tự động biên dịch trên mọi project Unity cũ.** Nếu không chắc có `Awaitable`, bắt đầu bằng coroutine hoặc `Task` kết hợp polling `AsyncOperation`, rồi nâng cấp khi biết API hỗ trợ.

Có thể dùng chỉ thị biên dịch có điều kiện như `#if UNITY_2023_1_OR_NEWER` cho mã phụ thuộc Awaitable **khi API đang gọi có mặt trong phiên bản đó**. Điều kiện về phiên bản không thay thế việc tra signature thực tế hoặc kiểm tra build cho nền tảng phát hành.

## 3. Coroutine: lựa chọn gắn chặt với frame và vòng đời Unity

Một coroutine là phương thức C# trả về `IEnumerator`; Unity thực hiện từng đoạn khi điều kiện `yield` được đáp ứng:

```csharp
using System.Collections;
using UnityEngine;

public sealed class DoorAnimation : MonoBehaviour
{
    [SerializeField] private Transform door;
    [SerializeField, Min(0f)] private float openTime = 1f;

    public void Open()
    {
        if (door != null)
        {
            StartCoroutine(OpenRoutine());
        }
    }

    private IEnumerator OpenRoutine()
    {
        Vector3 start = door.localPosition;
        Vector3 end = start + Vector3.up * 2f;

        float elapsed = 0f;

        while (elapsed < openTime)
        {
            if (door == null)
                yield break;

            elapsed += Time.deltaTime;
            float t = openTime <= 0f
                ? 1f
                : Mathf.Clamp01(elapsed / openTime);

            door.localPosition = Vector3.Lerp(start, end, t);
            yield return null;
        }

        if (door != null)
            door.localPosition = end;
    }
}
```

Đoạn trên minh họa việc **chia thao tác thành nhiều frame**, không sử dụng `Task.Run`. `Time.deltaTime` phản ánh thời gian theo `Time.timeScale`, nên nếu game pause bằng `timeScale = 0`, `elapsed` thường không tăng và animation dừng như mong muốn.

**Điểm cần kiểm tra khi học:** nếu `openTime = 0`, vòng lặp được bỏ qua và door được đặt thẳng tới vị trí cuối. Nếu script khác hủy `door`, việc kiểm tra `door == null` dùng ngữ nghĩa null của `UnityEngine.Object`.

### 3.1. Các cách `yield` và ý nghĩa thời gian

| Câu lệnh | Ý nghĩa cơ bản | Khi dùng |
| --- | --- | --- |
| `yield return null` | Tiếp tục ở một lượt cập nhật frame sau | Animation hoặc kiểm tra trạng thái theo frame |
| `yield return new WaitForSeconds(2f)` | Chờ thời lượng gameplay phụ thuộc scaled time | Cooldown theo thời gian game |
| `yield return new WaitForSecondsRealtime(2f)` | Chờ theo thời gian không chịu `Time.timeScale` | UI khi pause, hướng dẫn, đếm ngược độc lập |
| `yield return new WaitUntil(() => ready)` | Chờ cho predicate trả `true` | Khi điều kiện được cập nhật từ cơ chế khác |
| `yield return operation` | Chờ `AsyncOperation` được Unity báo hoàn tất | Scene/asset operation có hỗ trợ coroutine |

`WaitForSeconds` dùng scaled time và bắt đầu tính theo quy trình scheduler của Unity, nên không phải đồng hồ độ chính xác cao tuyệt đối. `WaitUntil` cũng **không phải một thread chạy nền**; predicate được kiểm tra theo nhịp cập nhật của Unity và có thể giữ tham chiếu qua closure. Với code chạy mỗi frame, nên cân nhắc tần suất cấp phát và Profiler.

### 3.2. Vòng đời coroutine

- Coroutine gắn với một `MonoBehaviour` đang chạy. Khi **GameObject bị SetActive(false)** hoặc bị hủy, Unity dừng coroutine gắn với nó; việc chỉ đặt `monoBehaviour.enabled = false` **không tự động dừng mọi coroutine** của component.
- `StopCoroutine`/`StopAllCoroutines` dừng phần tiếp theo của coroutine theo ngữ nghĩa Unity nhưng không thay bạn cleanup tài nguyên trong mọi tình huống. Nếu đang đăng ký event, mở handle hoặc giữ tài nguyên, cần thiết kế cách dọn chủ động.
- `yield return new WaitForSeconds(...)` **không phải `await Task.Delay(...)`**; hai cơ chế dùng lịch chạy và quy tắc thời gian khác nhau.
- Không dùng `Thread.Sleep` để “đợi 2 giây” trong main thread của Unity. Nó chặn thread đang chạy và làm game không cập nhật frame.

## 4. Task và async/await: đọc code tuyến tính mà không giữ thread chờ

Trong C#, một phương thức `async Task` có thể trả kết quả hoặc báo lỗi khi công việc kết thúc:

```csharp
using System;
using System.Threading;
using System.Threading.Tasks;

public static class DemoDataClient
{
    public static async Task<int> FetchScoreAsync(
        CancellationToken cancellationToken)
    {
        // Giả lập độ trễ của một API bất đồng bộ.
        await Task.Delay(1500, cancellationToken);

        cancellationToken.ThrowIfCancellationRequested();
        return 250;
    }
}
```

Ở đây, `Task.Delay` chỉ **hẹn hoàn tất sau một khoảng thời gian thực**, không làm phép tải dữ liệu nào. Khi thay bằng API HTTP/file/database thật, nên dùng chính API bất đồng bộ phù hợp nền tảng. `Task.Delay` không bị `Time.timeScale = 0` làm chậm theo scaled time như `WaitForSeconds`; tuy nhiên, app có thể bị hệ điều hành tạm dừng, nên continuation không được bảo đảm thực thi đúng millisecond đã hẹn.

Đọc code dùng `await`:

```csharp
public static async Task<int> GetFinalScoreAsync(
    CancellationToken cancellationToken)
{
    int fetched = await DemoDataClient.FetchScoreAsync(cancellationToken);
    return fetched + 10;
}
```

Khi gọi `await`, nếu `Task` chưa hoàn tất, phương thức trả quyền điều khiển cho bên gọi và tiếp tục phần còn lại sau khi Task hoàn thành. Exception phát sinh trong phần công việc bất đồng bộ được chuyển qua Task và có thể bị ném lại tại điểm `await`. Điều đó giúp code quản lý lỗi bằng `try`/`catch` và không cần chuỗi callback lồng sâu.

### 4.1. Task không đồng nghĩa chạy thread nền

`Task.Delay` không đòi một thread bận chờ suốt 1,5 giây. `await Task.Yield()` nhường quyền cho scheduler/context của luồng đang chạy; không mặc định đổi sang thread pool. `Task.Run` mới là ví dụ yêu cầu thread pool để xử lý CPU, và còn phụ thuộc khả năng hỗ trợ đa luồng của nền tảng.

Khi phương thức `async Task` được gọi **từ main thread Unity**, continuation của những `await` thông thường thường được đưa trở lại `UnitySynchronizationContext` đã bắt được, miễn là code không chủ động bỏ context (`ConfigureAwait(false)`) hoặc đổi thread theo cơ chế khác. Dù vậy, **không mặc định mọi callback của mọi SDK đều quay về main thread**; hãy đọc hợp đồng API và dùng cơ chế chuyển về main thread phù hợp trước khi thao tác scene/Transform/UI.

### 4.2. Tại sao không gọi Result hoặc Wait trên main thread?

Đoạn code sau dễ gây lỗi:

```csharp
// Ví dụ KHÔNG nên dùng trong Update hoặc callback Unity:
int score = DemoDataClient
    .FetchScoreAsync(CancellationToken.None)
    .Result;
```

`.Result` và `.Wait()` **chặn thread hiện tại** tới khi Task hoàn tất. Nếu Task cần continuation trên Unity main thread để hoàn tất, thao tác chờ đồng bộ có thể gây **deadlock**; ngay cả khi không deadlock, nó vẫn làm game đứng khung hình.

Giải pháp là cho toàn bộ chuỗi gọi bất đồng bộ sử dụng `await`, hoặc quản lý trạng thái hoàn tất qua event/state machine khi API Unity không cho phép `await` trực tiếp.

### 4.3. Task.WhenAll và giới hạn song song

```csharp
Task<int> a = DemoDataClient.FetchScoreAsync(token);
Task<int> b = DemoDataClient.FetchScoreAsync(token);

int[] results = await Task.WhenAll(a, b);
```

Nếu hai thao tác độc lập đều là I/O hoặc timer bất đồng bộ, chúng có thể **chồng lấp thời gian chờ**. Điều đó không có nghĩa hai thao tác C# làm việc trên hai thread. Nếu cả hai cùng thao tác một `GameObject` hoặc một file save, cần quy tắc thứ tự và quyền sở hữu; không chạy `WhenAll` mù quáng với Unity API mà engine yêu cầu thực hiện tuần tự.

Giả sử riêng hai API chờ độc lập lần lượt mất 0,4 giây và 0,7 giây, gọi tuần tự gần **1,1 giây** cộng overhead, còn hai thao tác bắt đầu cùng lúc có thể gần **0,7 giây** nếu không tranh chấp tài nguyên. Đây chỉ là mô hình lý tưởng, không phải bảo đảm trên mọi thiết bị và mạng.

## 5. Quản lý vòng đời MonoBehaviour và CancellationToken

Khác với coroutine, một `Task` C# do component khởi chạy **không mặc nhiên bị hủy khi GameObject bị Destroy**. Nó có thể tiếp tục sau khi component/scene đã mất; khi đó `transform`, `Text`, `Slider` hoặc `GameObject` được giữ từ trước có thể là Unity fake null.

Cần xác định rõ **ai sở hữu Task** và **khi nào phải ngừng theo dõi/cập nhật kết quả**. Đối với tác vụ gắn với thời gian component active, có thể tạo `CancellationTokenSource` và cancel trong `OnDisable`. Đối với tác vụ dài đến khi object bị hủy, có thể chọn `OnDestroy`. Đây là **chính sách kiến trúc**, không phải quy tắc chung rằng mọi Task đều phải cancel ở `OnDisable`.

### 5.1. Ví dụ hoàn chỉnh: thông báo UI xuất hiện sau độ trễ

Giả sử scene có `Text` của uGUI và một nút gọi `OnShowHintClicked` trong Inspector. Component dùng `Task.Delay` với token để đảm bảo không cập nhật UI sau khi nó bị disable:

```csharp
using System;
using System.Threading;
using System.Threading.Tasks;
using UnityEngine;
using UnityEngine.UI;

public sealed class AsyncHintPanel : MonoBehaviour
{
    [SerializeField] private Text hintText;
    private CancellationTokenSource currentRequest;

    public void OnShowHintClicked()
    {
        CancelCurrentRequest();

        var source = new CancellationTokenSource();
        currentRequest = source;

        // Không bỏ mặc exception: RunHintAsync tự xử lý.
        _ = RunHintAsync(source);
    }

    private async Task RunHintAsync(CancellationTokenSource owner)
    {
        try
        {
            if (hintText != null)
                hintText.text = "Đang chuẩn bị gợi ý...";

            await Task.Delay(1500, owner.Token);

            // Kiểm tra lại sau await vì scene/UI có thể đã thay đổi.
            if (this == null || !isActiveAndEnabled || hintText == null)
                return;

            hintText.text = "Kiểm tra nhiệm vụ trong bản đồ.";
        }
        catch (OperationCanceledException)
        {
            // Người chơi bấm lại, panel tắt hoặc object bị hủy.
        }
        catch (Exception exception)
        {
            if (this != null)
                Debug.LogException(exception, this);
        }
        finally
        {
            if (ReferenceEquals(currentRequest, owner))
                currentRequest = null;

            owner.Dispose();
        }
    }

    private void OnDisable()
    {
        CancelCurrentRequest();
    }

    private void OnDestroy()
    {
        CancelCurrentRequest();
    }

    private void CancelCurrentRequest()
    {
        var request = currentRequest;
        currentRequest = null;

        if (request != null && !request.IsCancellationRequested)
            request.Cancel();

        // Việc Dispose được thực hiện trong RunHintAsync.finally
        // sau khi chính Task hoàn tất và xử lý cancel.
    }
}
```

**Giải thích từng chi tiết:**

1. `OnShowHintClicked` là callback `void` dành cho UI Unity; nó khởi chạy một Task và **phương thức bên trong chủ động xử lý exception**. Cách viết `_ = ...` không tự quan sát lỗi; nếu bỏ `try/catch` trong `RunHintAsync`, exception có thể không được báo ở nơi mong muốn.
2. Khi người chơi bấm liên tiếp, `CancelCurrentRequest` báo hủy Task cũ, rồi tạo yêu cầu mới. Mỗi yêu cầu sở hữu **CancellationTokenSource riêng**, tránh việc yêu cầu cũ dọn nguồn token của yêu cầu mới.
3. `Task.Delay(1500, owner.Token)` có khả năng kết thúc bằng `OperationCanceledException` nếu token bị cancel. Không có “hủy thread”: đây là yêu cầu phối hợp mà API `Task.Delay` có hỗ trợ.
4. Sau `await`, kiểm tra `this == null` theo ngữ nghĩa Unity và trạng thái component trước khi truy cập UI. Nếu trường `hintText` bị mất tham chiếu, phương thức không tiếp tục cập nhật.
5. `finally` giải phóng `CancellationTokenSource` của chính yêu cầu, không dispose token source ngay trong `CancelCurrentRequest` khi Task cũ có thể đang xử lý việc hủy.
6. Vì `RunHintAsync` bắt đầu từ callback Unity main thread và không chủ động chuyển context, code UI sau `Task.Delay` dự kiến tiếp tục trên Unity context. Nếu thay bằng API trả về từ worker thread hoặc `ConfigureAwait(false)`, phải **chuyển lại main thread một cách tường minh** trước khi dùng Unity API.

Đây là ví dụ dành cho `Task` có cơ chế cancel. Nếu thay `Task.Delay` bằng `SceneManager.LoadSceneAsync`, **token không tự ngừng tải scene**, và chiến lược cancel phải thay đổi theo hợp đồng operation của Unity.

### 5.2. Có nên dùng async void?

`async void` chỉ phù hợp khi bạn **bắt buộc triển khai callback trả về `void`**, như một event handler/Unity event, và bạn tự bắt lỗi trong thân hàm. Với logic nghiệp vụ thông thường, ưu tiên `async Task` hoặc `async Task<T>` để bên gọi `await` được và quan sát exception.

Không dùng `async void` cho cả chuỗi nghiệp vụ rồi tin rằng `try/catch` bên gọi sẽ thấy toàn bộ lỗi phát sinh sau `await`. Một ngoại lệ trong `async void` không đi qua một Task mà người gọi có thể `await`.

### 5.3. Token không có nghĩa mọi API đều hỗ trợ hủy

`CancellationToken` là **tín hiệu đề nghị hủy**. Nó chỉ thật sự làm dừng hoặc ngắt một thao tác nếu code hoặc API nhận token và kiểm tra/xử lý token đó. Để hủy một tác vụ CPU tự viết, cần gọi `ThrowIfCancellationRequested()` hoặc kiểm tra token tại các điểm thích hợp; nhưng không nên kiểm tra quá dày khiến phép tính bị chậm không cần thiết.

Các phiên bản Unity mới có thể cung cấp token liên quan tới vòng đời `MonoBehaviour` hoặc ứng dụng; tên API và cách sử dụng cần được đối chiếu với **phiên bản project hiện tại**. Cặp `CancellationTokenSource` + `OnDisable`/`OnDestroy` như ví dụ vẫn hữu ích để hiểu rõ quyền sở hữu, nhất là ở project cũ.

## 6. Kết hợp AsyncOperation với Task hoặc coroutine

`SceneManager.LoadSceneAsync` trả về `AsyncOperation`. Cách chờ tương thích rộng là coroutine:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SceneLoadWithCoroutine : MonoBehaviour
{
    public void LoadGameplay()
    {
        StartCoroutine(LoadRoutine());
    }

    private IEnumerator LoadRoutine()
    {
        AsyncOperation operation =
            SceneManager.LoadSceneAsync("Gameplay");

        if (operation == null)
            yield break;

        while (!operation.isDone)
        {
            Debug.Log("Scene progress: " + operation.progress);
            yield return null;
        }
    }
}
```

Đảm bảo scene **Gameplay** tồn tại trong Scene List/Build Settings của build và điều phối không gọi tải trùng. Việc ghi log ở mỗi frame là để quan sát ngắn hạn; **không nên để log dày trong game phát hành** vì tạo chi phí, allocation và lượng log lớn.

### 6.1. Cầu nối AsyncOperation sang Task ở phiên bản cũ

Trong project có `Task` nhưng **chưa có API awaitable cho `AsyncOperation`**, có thể tạo một hàm theo dõi bằng `Task.Yield()`:

```csharp
using System;
using System.Threading.Tasks;
using UnityEngine;

public static class AsyncOperationTaskBridge
{
    public static async Task WaitForCompletionAsync(
        AsyncOperation operation,
        Action<float> reportProgress = null)
    {
        if (operation == null)
            throw new ArgumentNullException(nameof(operation));

        while (!operation.isDone)
        {
            reportProgress?.Invoke(operation.progress);
            await Task.Yield();
        }

        reportProgress?.Invoke(1f);
    }
}
```

Gọi hàm này từ **Unity main thread** để callback cập nhật UI hoặc đọc trạng thái operation trên thread thích hợp. `Task.Yield` dùng scheduler/context đã bắt; nếu gọi từ thread pool và thiếu Unity context, không được giả định nó tự chuyển sang Unity main thread.

Hàm trên chờ **cho tới khi `operation.isDone`**, không tạo operation khác và không tự hủy operation. Nếu `allowSceneActivation = false`, tiến độ của tải scene có thể dừng ở khoảng **0,9** và `isDone = false` cho tới khi cho phép kích hoạt; khi đó lời gọi `WaitForCompletionAsync` vẫn đang chờ. Phải quản lý việc mở khóa activation ở nơi điều phối, không chờ hàm này hoàn tất trước rồi mới đặt `allowSceneActivation = true`.

**Lưu ý quan trọng:** wrapper kiểu Task có thể giúp code tiêu thụ kết quả thuận tiện nhưng **không biến operation thành Task có khả năng hủy thực sự**. Nếu chỉ dừng theo dõi bằng token mà operation tải scene vẫn chạy, game cần điều phối tránh chuyện scene mới bất ngờ kích hoạt sau khi UI đã về menu.

### 6.2. Đừng hiểu sai progress và activation

Các thuộc tính liên quan:

- `operation.progress`: giá trị tiến độ được Unity báo cho thao tác, **không phải phần trăm byte tải hoặc tổng thời gian còn lại**.
- `operation.isDone`: thông báo operation hoàn tất.
- `operation.allowSceneActivation`: có thể giữ bước kích hoạt scene ở một số luồng tải, nhưng **không phải lệnh hủy**.
- `AsyncOperation.completed`: sự kiện thông báo hoàn tất, có thể dùng để ghép callback; phải chú ý lifetime của đối tượng đăng ký và callback.

Khi tắt activation, `progress` thường dừng ở khoảng 0,9, `isDone` vẫn `false`. UI có thể ghi **“Đang chuẩn bị scene”**, rồi **“Đang mở màn chơi”** khi bắt đầu kích hoạt. Chỉ công bố **“Sẵn sàng chơi”** sau khi những hệ thống gameplay cần thiết (player, camera, HUD, dữ liệu nhiệm vụ) đã xác nhận sẵn sàng, không chỉ sau khi progress = 0,9.

Khi `LoadSceneMode.Single` thay scene, component loading UI ở scene cũ có thể bị hủy. Vì vậy, việc tiếp tục truy cập UI sau `await`/coroutine có thể gặp wrapper Unity đã hủy. Đối với loading screen xuyên scene, hãy dùng **coordinator có vòng đời rõ** (bootstrap scene, loading scene/additive hoặc manager được giữ có kiểm soát).

## 7. UnityEngine.Awaitable ở phiên bản có hỗ trợ

Từ các phiên bản Unity hiện đại có `UnityEngine.Awaitable`, engine cung cấp kiểu async tích hợp hơn cho việc đợi frame, điều phối thread và một số operation Unity. **Chỉ dùng API khi phiên bản đang build thực sự hỗ trợ**; một đoạn trong tài liệu Unity mới có thể không compile trên project cũ.

Ví dụ dưới đây dùng `Awaitable.NextFrameAsync()` ở nhánh Unity hỗ trợ, và dùng coroutine làm phương án thay thế:

```csharp
using System;
using System.Collections;
using UnityEngine;

public sealed class NextFrameExample : MonoBehaviour
{
    [SerializeField] private Transform marker;

    public void OnAdvanceClicked()
    {
#if UNITY_2023_1_OR_NEWER
        // OnAdvanceUnityAsync tự bắt exception.
        OnAdvanceUnityAsync();
#else
        StartCoroutine(AdvanceCoroutine());
#endif
    }

#if UNITY_2023_1_OR_NEWER
    private async void OnAdvanceUnityAsync()
    {
        try
        {
            await Awaitable.NextFrameAsync();

            if (this == null || marker == null)
                return;

            marker.position += Vector3.up;
        }
        catch (Exception exception)
        {
            if (this != null)
                Debug.LogException(exception, this);
        }
    }
#else
    private IEnumerator AdvanceCoroutine()
    {
        yield return null;

        if (marker != null)
            marker.position += Vector3.up;
    }
#endif
}
```

Các ví dụ khác của API Awaitable ở phiên bản tương ứng có thể gồm `Awaitable.WaitForSecondsAsync`, `Awaitable.MainThreadAsync` và `Awaitable.BackgroundThreadAsync`. Hãy kiểm tra chữ ký, chính sách thời gian và overload hủy trong **tài liệu đúng phiên bản Unity** thay vì đoán dựa vào tên. Nếu muốn viết code chung cho nhiều nhánh Unity, cần chia phần phụ thuộc version và build thử tất cả mục tiêu.

### 7.1. Awaitable khác Task ở ba điểm thiết kế

1. **Pooling:** `UnityEngine.Awaitable` sử dụng cơ chế pooling trong các phiên bản hỗ trợ; **không nên await cùng một instance Awaitable hai lần**. Điều này khác với một `Task` đã hoàn tất thường có thể được nhiều nơi `await` để đọc kết quả. Nếu nhiều hệ thống cần quan sát cùng một operation, hãy thiết kế rõ điểm hoàn tất và phát kết quả theo giao ước riêng.
2. **Continuation:** callback chờ Awaitable có thể chạy **đồng bộ ngay khi Awaitable hoàn tất**, thay vì luôn được enqueue giống cách nhiều Task tiếp tục. Do đó, không nên giả định code sau `await` luôn chờ sang frame mới trừ khi bạn dùng API như `NextFrameAsync`.
3. **Thread context:** `MainThreadAsync`/`BackgroundThreadAsync` cho phép điều phối thread phù hợp, nhưng Unity API tương tác scene/Transform/UI vẫn cần chạy trên main thread. Nếu nhảy sang background thread rồi dùng `transform.position` trực tiếp, code vẫn không hợp lệ.

Ví dụ mô tả ý tưởng thread switching trên bản Unity có API phù hợp:

```csharp
#if UNITY_2023_1_OR_NEWER
using UnityEngine;

public static class AwaitableThreadExample
{
    public static async Awaitable<int> SumOnBackgroundAsync(int[] values)
    {
        // Giả sử values là snapshot C# không bị thread khác sửa.
        await Awaitable.BackgroundThreadAsync();

        int total = 0;
        for (int i = 0; i < values.Length; i++)
            total += values[i];

        await Awaitable.MainThreadAsync();
        return total;
    }
}
#endif
```

Ở ví dụ này, bên tính toán chỉ đọc **mảng số C#**, không truy cập GameObject/Unity API từ background thread. Không gọi hàm này ở cấu hình/nền tảng không hỗ trợ luồng nền tương ứng. **Nếu điều kiện build của project chỉ hỗ trợ một main thread**, hãy chọn cách chia việc qua frame hoặc giải pháp được Unity hỗ trợ cho nền tảng đó.

### 7.2. Không tự chuyển đổi tràn lan giữa Task và Awaitable

Cả `Task` và `Awaitable` đều cho phép cú pháp `await`, nhưng là các kiểu độc lập với semantics khác nhau. Tránh viết wrapper chỉ để đổi kiểu vì “muốn thống nhất mọi async thành Task” nếu không có nhu cầu cụ thể; wrapper có thể tạo allocation, làm mờ quy tắc hủy, thay đổi thread/continuation hoặc khiến người gọi await lại một Awaitable đã được pool.

Khi giao tiếp thư viện .NET trả `Task<T>`, có thể giữ `Task<T>` ở lớp I/O; khi đợi frame Unity, dùng coroutine/Awaitable thích hợp. **Sự thống nhất nên nằm ở contract và quyền sở hữu**, không nhất thiết ở việc ép mọi API về một kiểu trả về.

## 8. Công việc CPU nặng, Task.Run và giới hạn nền tảng

Một phép tính thuật toán đường đi, tổng hợp điểm hoặc xử lý dữ liệu có thể được chuyển sang worker thread trong môi trường hỗ trợ **thread pool**. Ví dụ với mảng C# thuần túy:

```csharp
using System.Threading;
using System.Threading.Tasks;

public static class NumberAnalysis
{
    public static Task<int> CountPositiveAsync(
        int[] numbers,
        CancellationToken cancellationToken)
    {
        // Không truy cập UnityEngine.Object trong đoạn chạy nền.
        return Task.Run(() =>
        {
            int count = 0;

            for (int i = 0; i < numbers.Length; i++)
            {
                if ((i & 255) == 0)
                    cancellationToken.ThrowIfCancellationRequested();

                if (numbers[i] > 0)
                    count++;
            }

            return count;
        }, cancellationToken);
    }
}
```

`Task.Run` chỉ đáng dùng nếu lượng công việc đủ lớn để bù overhead scheduling và môi trường có thread pool phù hợp. Với mảng vài phần tử, gọi hàm đồng bộ có thể nhanh và dễ hiểu hơn. Trước khi chuyển sang background, lấy **snapshot dữ liệu thuần C#** trên main thread và tránh để worker đọc một danh sách đang bị script khác sửa.

**Không làm như sau trong Task.Run:**

```csharp
// SAI: chạm Transform của Unity từ worker thread.
await Task.Run(() =>
{
    transform.position += Vector3.right;
});
```

Nhiều Unity API không thread-safe và yêu cầu main thread. Hướng đúng là tính số liệu trên worker (nếu hỗ trợ), đợi kết quả về đúng Unity context/main thread, rồi cập nhật `Transform`/GameObject tại đó.

Trên **WebGL** và những nền tảng/hình thức build có giới hạn đa luồng, không được mặc định `Task.Run` có một worker thread hoạt động như Windows/macOS. Những phiên bản, cấu hình và trình duyệt khác nhau có thể giới hạn thread hoặc cách thực thi. Với xử lý nặng trên thiết bị đích, cân nhắc **Unity Job System/Burst** hoặc chia việc thành nhiều frame theo API tương thích, rồi đo hiệu năng thực tế.

### 8.1. Tránh gây allocation vô ích

Dùng `async`/`await` có thể tạo state machine, callback, token source và đối tượng phục vụ việc theo dõi, tùy compiler/runtime. `Task.Run` với lambda capture có thể tạo closure; `Task.Delay` được gọi 1.000 lần mỗi frame cũng không miễn phí.

Không cần loại bỏ mọi async để tránh GC: hãy dùng **Profiler/GC Alloc**, đo đúng số lượt gọi và chỉ tối ưu đường nóng. Một lượt đọc file save khi vào menu có thể chấp nhận allocation; một thao tác tạo hàng trăm Task mỗi frame trong `Update` thường nên được thiết kế lại.

## 9. Quản lý thời gian, pause và race condition

### 9.1. Chọn đồng hồ cho đúng chức năng

| Nhu cầu | Cơ chế phù hợp | Khi `Time.timeScale = 0` |
| --- | --- | --- |
| Gameplay cooldown theo thời gian trò chơi | Bộ đếm `Time.deltaTime`, `WaitForSeconds` | Thường dừng tiến |
| UI chờ theo thời gian thực trong pause menu | `Time.unscaledDeltaTime`, `WaitForSecondsRealtime` hoặc API timer thật | Tiếp tục tiến theo đồng hồ tương ứng |
| Delay của thư viện .NET | `Task.Delay` | Không dùng trực tiếp `Time.timeScale` |
| Chờ frame cập nhật | `yield return null`, API next-frame Unity phù hợp | Tiếp tục ở frame mới nếu Player Loop còn chạy |
| Logic vật lý | `FixedUpdate` và thời gian cố định của engine | Phụ thuộc nhịp vật lý/scale; không đánh đồng với `Update` |
| Timeout kết nối | API network, `CancellationToken`, đồng hồ thật | Không nên dùng scaled game time |

**Cẩn thận trên mobile:** khi ứng dụng bị đưa vào nền, hệ điều hành có thể tạm ngừng Player Loop hoặc task scheduler; timer đạt deadline không có nghĩa callback đã chạy đúng thời điểm thật. Khi ứng dụng quay lại, hãy kiểm tra trạng thái/timeout theo đồng hồ phù hợp thay vì giả định một callback đã được xử lý.

### 9.2. Race condition của hai yêu cầu bất đồng bộ

Giả sử người chơi chọn kẻ địch A, code bắt đầu tải chi tiết A; ngay sau đó chọn B, code bắt đầu tải chi tiết B. Nếu kết quả A về sau B, UI có thể hiển thị **A dù người chơi đang chọn B**.

Một cách đơn giản là dùng **generation/request ID**:

```csharp
private int requestVersion;

public async void OnTargetSelected(int targetId)
{
    int version = ++requestVersion;

    try
    {
        var data = await FetchTargetInfoAsync(targetId);

        if (this == null || version != requestVersion)
            return;

        ApplyInfoToUi(data); // Chỉ trên main thread Unity.
    }
    catch (System.Exception exception)
    {
        if (this != null && version == requestVersion)
            Debug.LogException(exception, this);
    }
}
```

Đây là **mã minh họa ý tưởng**: `FetchTargetInfoAsync` và `ApplyInfoToUi` do dự án cung cấp. Cơ chế version **bỏ qua kết quả đã lỗi thời**, không có nghĩa API tải nền đã bị hủy. Nếu API hỗ trợ token, nên kết hợp token để tiết kiệm tài nguyên. Nếu đối tượng UI bị tắt/hủy, còn cần chính sách lifecycle như mục 5.

Một cờ `bool loading` có thể chặn yêu cầu trùng, nhưng đôi khi người chơi thực sự muốn thay yêu cầu cũ bằng yêu cầu mới. Khi đó cần xác định **cancel, replace, ignore hay queue**, tránh cập nhật UI sai thứ tự.

### 9.3. Không coi "Task đã hoàn tất" là "gameplay sẵn sàng"

Trong chuyển scene, một Task hoàn thành việc tải dữ liệu không chắc prefab đã instantiate, audio đã cấu hình hoặc player có thể nhận input. Nên phân chia các trạng thái:

```text
Idle
  ↓
LoadingAssets / LoadingScene
  ↓
ActivatingScene
  ↓
InitializingGameplay
  ↓
Ready hoặc Failed
```

State machine rõ ràng cho phép loading screen hiển thị đúng thông điệp, khóa nút trùng và xử lý lỗi có khả năng retry. Khi chuyển scene kiểu Single, nhớ rằng GameObject chứa loading UI cũ có thể bị hủy, nên coordinator cần vòng đời tương ứng.

## 10. Xử lý lỗi, hủy, kiểm thử và đo hiệu năng

### 10.1. Thiết kế xử lý lỗi

Các nguồn lỗi có thể khác nhau:

| Nguồn lỗi | Điều thường cần làm | Điều không nên làm |
| --- | --- | --- |
| `Task` bị cancel | Bắt `OperationCanceledException` ở ranh giới nghiệp vụ thích hợp | Ghi mọi cancellation như crash hệ thống |
| HTTP/network | Kiểm tra mã lỗi/timeout, retry có giới hạn nếu an toàn | Gọi retry vô hạn mỗi frame |
| `AsyncOperation` scene | Kiểm tra scene hợp lệ trước khi bắt đầu, quan sát state và log | Tự tưởng token đã hủy scene load đang chạy |
| Đối tượng Unity bị hủy trong lúc await | Kiểm tra lifetime/Unity fake null và không thao tác lên scene cũ | Tiếp tục cập nhật `Transform`/UI cũ |
| Lỗi logic trong continuation | Bắt/log exception ở Task được await | Bỏ mặc `async void` hoặc fire-and-forget Task |
| Hết bộ nhớ/ứng dụng bị OS đóng | Giảm bộ nhớ đỉnh, lưu checkpoint đúng lúc, xem crash logs | Đảm bảo rằng `catch` có thể xử lý mọi trường hợp tiến trình bị kill |

Khi ứng dụng shutdown, không nên để một Task đang đợi callback ở scene cũ không còn ai sở hữu. Hãy xác định **điểm cancel và điểm cleanup**. Với async I/O có tài nguyên, dùng `try/finally` hoặc cơ chế dispose của API thích hợp. Với Unity native objects, dùng chính sách `Destroy`, unload và release của engine; **GC/cancellation không tự giải phóng mọi tài nguyên native**.

### 10.2. Quy trình kiểm thử có thể lặp lại

1. **Chạy bình thường:** phát yêu cầu async, quan sát UI không bị đứng và kết quả cập nhật đúng.
2. **Bấm nhanh liên tiếp:** hai thao tác trùng hoặc khác nhau; xác nhận không nhân đôi callback, không hiển thị kết quả cũ.
3. **Disable/Destroy giữa lúc chờ:** tắt panel, unload scene hoặc hủy target trước khi Task xong; không có `MissingReferenceException`.
4. **Pause bằng `Time.timeScale = 0`:** xác nhận chờ gameplay và chờ UI dùng đúng loại đồng hồ.
5. **Tắt/bật Domain Reload:** chạy Play Mode liên tiếp nếu project dùng tùy chọn đó; kiểm tra static cache và event không giữ listener cũ.
6. **Lỗi và timeout:** giả lập thất bại I/O hoặc scene không hợp lệ; UI có thông điệp và đường phục hồi phù hợp.
7. **Thiết bị đích:** so sánh Editor với Development Build trên Android/PC/Web theo mục tiêu; kiểm tra thread support, tạm dừng app và thời gian tải thật.
8. **Hồ sơ hiệu năng:** Unity Profiler xem CPU time, GC Alloc, frame spikes, `Awake`/`Start` khi scene kích hoạt; nếu cần dùng ProfilerMarker quanh phần callback sau await.

Một phương thức `async` có thể chạy code đồng bộ giữa hai `await`. Nếu đoạn đó tạo hàng trăm prefab hoặc xử lý lượng lớn dữ liệu, nó vẫn tốn CPU main thread. Để xác định nguyên nhân khựng frame, hãy đo **vùng code cụ thể**, không gắn nhãn mọi async là “không chặn”.

### 10.3. Checklist trước khi đưa vào dự án thật

- Phiên bản Unity và API profile có thực sự hỗ trợ **Task/Awaitable** đang dùng?
- API gốc trả về `IEnumerator`, `AsyncOperation`, `Task` hay `Awaitable`?
- Đoạn code có chạy trên **Unity main thread** ở nơi truy cập Transform, GameObject, UI, Asset không?
- Có token/lifecycle owner, error handling và quy tắc hủy theo **khả năng thật** của API không?
- Đã phân biệt **scaled time, unscaled time, wall-clock delay** chưa?
- Có nguy cơ hai yêu cầu cùng ghi vào UI/state, hoặc callback chạy sau khi scene unload không?
- Có đang dùng `.Result`, `.Wait()`, `Thread.Sleep` trên main thread không?
- Trên thiết bị đích, thao tác có còn hoạt động nếu WebGL/IL2CPP có hạn chế nền tảng không?
- Đã kiểm tra Profiler, memory allocation và đường phục hồi khi gặp lỗi chưa?

## 11. Bài thực hành: phối hợp timer UI, tải scene và trạng thái bất đồng bộ

### 11.1. Bối cảnh

Giả sử một game Unity có scene `MainMenu` và `Forest`; khi nhấn **Bắt đầu**, menu hiển thị thông báo giới thiệu trong **1,5 giây thời gian thực**, sau đó yêu cầu tải scene `Forest`. Trong khi chờ, UI hiển thị progress. Game hỗ trợ nút **Pause** đặt `Time.timeScale = 0`. Người chơi có thể bấm Bắt đầu liên tiếp, hoặc quay về menu trước khi yêu cầu tải thực sự được gửi.

Ở một thao tác khác, menu cần tải **hai bộ dữ liệu độc lập**: A mất 0,4 giây, B mất 0,7 giây, cả hai đều có API async trả `Task<T>`. Giả định thời gian được nêu là thời gian chờ riêng của API, không có tranh chấp I/O và overhead khác bằng 0 để tiện so sánh.

**Yêu cầu:**

1. Chọn cơ chế chờ 1,5 giây trong UI pause menu, và giải thích vì sao `WaitForSeconds(1.5f)` không phải lựa chọn nếu muốn thời gian thật.
2. Dựng trạng thái `Idle → WaitingIntro → LoadingScene → Activating → Ready`, kèm nhánh `Failed`. Ở trạng thái nào nút Bắt đầu phải bị vô hiệu hóa?
3. Nếu dùng `Task.Delay(1500, token)`, hủy khi đang chờ giới thiệu có nghĩa gì? Khi nào cần bắt đầu gọi `LoadSceneAsync` để không tạo scene operation rồi mới phát hiện người chơi muốn hủy?
4. Nếu `AsyncOperation.progress = 0.9` và `allowSceneActivation = false`, scene đã sẵn sàng cho người chơi điều khiển chưa? Có thể coi việc cancel một Task đang theo dõi là đã hủy operation Unity không?
5. Tính thời gian lý tưởng để tải A, B **tuần tự** và với `Task.WhenAll` khi hai thao tác độc lập; việc này có nghĩa đã chạy hai thread không?
6. Nêu ba test bắt buộc khi chuyển MainMenu sang Forest: đóng UI lúc đang chờ, nhấn Bắt đầu nhiều lần, pause/resume trong lúc loading. Nếu build WebGL, em sẽ kiểm tra thêm điều gì?

### 11.2. Gợi ý tự đối chiếu

**Câu 1.** Với yêu cầu theo thời gian thực, dùng `WaitForSecondsRealtime(1.5f)`, `Task.Delay(1500, token)` hoặc API unscaled/time phù hợp của phiên bản. `WaitForSeconds` dùng scaled time, nên khi `Time.timeScale = 0`, thời gian chờ gameplay không tiến như thời gian thực. Đừng dùng `Thread.Sleep(1500)` vì nó chặn main thread.

**Câu 2.** Nút Bắt đầu cần bị vô hiệu hóa **từ lúc nhận request**, hoặc phải có cờ bảo vệ để chỉ một flow tồn tại; trạng thái `WaitingIntro`, `LoadingScene` và `Activating` không tạo thêm operation. Chỉ chuyển `Ready` khi hệ thống gameplay xác nhận player, camera và input đã sẵn sàng.

**Câu 3.** Nếu token được truyền vào `Task.Delay` và bị cancel, thời gian chờ kết thúc bằng cancellation, nhánh logic sau `await` không tiếp tục (trừ khi code cố ý nuốt lỗi rồi làm tiếp). Nếu muốn nút quay lại có thể hủy an toàn, **hãy trì hoãn việc tạo `LoadSceneAsync` cho tới sau phần giới thiệu đã hoàn tất** và token còn hợp lệ. Một khi scene operation đã chạy, cần tuân thủ giới hạn cancel của Unity.

**Câu 4.** Chưa. 0,9 trong khi khóa activation là giai đoạn scene thường đã chuẩn bị xong để kích hoạt nhưng `isDone` vẫn `false`. Cancel Task **chỉ dừng code đang đợi nếu nó tôn trọng token**, không tự hủy `AsyncOperation`; không nên phát load mới chồng lên operation đang chờ.

**Câu 5.** Tuần tự khoảng `0,4 + 0,7 = 1,1` giây. Nếu bắt đầu đồng thời rồi `await Task.WhenAll`, lý tưởng khoảng `max(0,4, 0,7) = 0,7` giây. Không kết luận có hai worker thread: chồng lấp thời gian chờ I/O/timer không đồng nghĩa song song CPU.

**Câu 6.** Kiểm tra token hủy khi đóng UI để không cập nhật object đã hủy; bảo vệ nút để chỉ một load flow; kiểm tra time scale không làm spinner/đếm thời gian thực dừng. Trên WebGL, kiểm tra hỗ trợ thread pool/Task.Run thực tế và API network/file phù hợp nền tảng, không suy từ kết quả chạy trong Editor Windows.

### 11.3. Đạt yêu cầu khi

- Phân biệt **asynchronous** với **parallel** và main-thread blocking.
- Chọn đúng giữa **coroutine, Task, AsyncOperation, Awaitable** theo API và phiên bản Unity.
- Không tạo lỗi do `async void` thiếu xử lý exception hoặc `.Result` chặn main thread.
- Biết dùng **CancellationToken** khi API hỗ trợ; không tự nhận có thể cancel `LoadSceneAsync` bất kỳ lúc nào.
- Kiểm tra Unity Object và scene lifetime sau mỗi `await`; không cập nhật UI cũ.
- Phân biệt scaled/unscaled time và bảo vệ kết quả request khỏi race condition.
- Có kịch bản thử nghiệm trên thiết bị đích và phép đo Profiler phù hợp.

**Kết quả cần đạt:** người học kết hợp được các cơ chế bất đồng bộ do phiên bản Unity hỗ trợ, dùng `async`/`await` an toàn bên cạnh coroutine và `AsyncOperation`, phân biệt việc nhường frame với chuyển sang worker thread, quản lý lỗi/cancellation/lifecycle của `MonoBehaviour`, và tổ chức luồng tải dữ liệu, scene, UI mà không gây khựng main thread hoặc cập nhật đối tượng đã bị hủy.
