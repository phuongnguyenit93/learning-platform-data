# Hủy tác vụ khi đổi scene hoặc đối tượng không còn tồn tại

## Mục tiêu bài học

Một game Unity thường có những thao tác **không hoàn thành ngay trong một frame**: chờ hiệu ứng mở cửa, hiển thị thông báo sau vài giây, tải prefab/texture, lấy dữ liệu từ dịch vụ, phát nhạc và chuyển scene. Nếu thao tác tiếp tục chạy sau khi người chơi đã rời màn hoặc GameObject nhận kết quả bị hủy, code có thể cập nhật UI không còn tồn tại, tạo đối tượng vào scene sai, sử dụng tài nguyên đã giải phóng hoặc phát sinh lỗi `MissingReferenceException`.

Trong chương **Thời gian và bất đồng bộ** của module **GAME_UNITY**, bài này tập trung vào **quyền sở hữu tác vụ** và **cách dừng công việc đúng lúc**. Điều này giúp các scene, GameObject, prefab và script C# kế thừa `MonoBehaviour` hoạt động ổn định trong những luồng gameplay, vật lý, hình ảnh, âm thanh và quản lý tài nguyên có thay đổi scene, object pooling hoặc tải nội dung trễ.

Sau bài học, bạn có thể:

1. Phân biệt `Coroutine`, `Task`/`async-await` và `UnityEngine.Awaitable` về vòng đời và cơ chế hủy.
2. Chọn thời điểm hủy khi `OnDisable`, `OnDestroy`, scene unload, bắt đầu chuyển scene, yêu cầu mới thay thế yêu cầu cũ hoặc ứng dụng thoát.
3. Dùng `StopCoroutine`, `CancellationTokenSource`, `CancellationToken` và `destroyCancellationToken` đúng chức năng.
4. Không cập nhật `Transform`, UI hay component thuộc scene đã unload sau một lệnh `await`.
5. Xử lý `OperationCanceledException` như một trường hợp dự kiến, đồng thời vẫn ghi nhận lỗi thật.
6. Kiểm thử các tình huống đổi màn giữa chừng, click hai lần, tắt/bật UI, hủy prefab và tải nội dung bất đồng bộ.

> **Nguyên tắc cốt lõi:** công việc bất đồng bộ phải có **owner** rõ ràng. Khi owner không còn cần kết quả, phải **phát tín hiệu hủy** và **không sử dụng kết quả cũ**, ngay cả khi tác vụ bên dưới không thể bị dừng hoàn toàn.

---

## 1. Tại sao kiểm tra null sau khi await chưa đủ?

Giả sử trong scene `Level01` có một `ResultPanel` dùng để thông báo mở khóa vật phẩm. Người chơi nhấn nút, script bắt đầu chờ 3 giây. Sau 1 giây, người chơi chuyển sang `MainMenu` bằng `SceneManager.LoadScene(..., LoadSceneMode.Single)`. Các GameObject thường của `Level01` bị hủy; tuy nhiên, một `Task` đang chờ `Task.Delay` **không tự hủy chỉ vì component bắt đầu nó đã bị destroy**.

Code có vấn đề:

~~~csharp
using System.Threading.Tasks;
using UnityEngine;

public class UnsafeRewardPanel : MonoBehaviour
{
    [SerializeField] private GameObject successBadge;

    public async void ShowRewardLater()
    {
        await Task.Delay(3000);

        // Scene có thể đã unload và successBadge bị hủy.
        successBadge.SetActive(true);
    }
}
~~~

Các rủi ro:

- `ShowRewardLater` được khai báo `async void`, nên rất khó theo dõi hoàn thành và quản lý exception; nó thích hợp chủ yếu cho một số event handler bắt buộc có chữ ký `void`, không phải API tác vụ mặc định.
- `Task.Delay` hoạt động theo thời gian thực và không liên kết với vòng đời của `MonoBehaviour`.
- Một component Unity đã bị hủy có thể còn **managed wrapper** của C#; Unity định nghĩa phép so sánh `== null` đặc biệt cho đối tượng native đã hủy.
- `successBadge` có thể đã bị hủy, hoặc một panel mới đã được tạo nhưng thao tác cũ **không tự nhận biết** rằng nó đã lỗi thời.
- Kể cả thêm `if (successBadge != null)`, tác vụ vẫn có thể chạy thừa, tiêu tốn tài nguyên, và đôi khi cập nhật một UI còn sống nhưng **không còn là UI đúng ngữ cảnh**.

Do đó cần hai lớp phòng vệ:

1. **Hủy công việc theo vòng đời và yêu cầu nghiệp vụ** bằng coroutine handle hoặc cancellation token.
2. **Kiểm tra tính hợp lệ và tính mới của kết quả** trước khi áp dụng vào đối tượng Unity.

## 2. Nắm chính xác các loại vòng đời

Một lệnh bất đồng bộ có thể gắn với những phạm vi khác nhau:

| Phạm vi owner | Khi nào cần hủy? | Ví dụ |
| --- | --- | --- |
| **Một lượt bật UI** | `OnDisable` hoặc khi panel bị đóng. | Chờ hiển thị tooltip, tải ảnh preview. |
| **Một MonoBehaviour instance** | `OnDestroy`. | Công việc tồn tại qua tắt/bật component nhưng không được qua lúc object bị destroy. |
| **Một GameObject/prefab instance** | Khi object bị disable, despawn, destroy hoặc đưa về pool tùy thiết kế. | Đếm ngược của quái, hiệu ứng vũ khí. |
| **Một scene** | Ngay khi quyết định rời scene hoặc khi scene bị unload. | Nạp dữ liệu HUD của một level. |
| **Một lượt yêu cầu** | Khi request mới thay thế request cũ, người chơi hủy thao tác hoặc timeout. | Tìm kiếm item, chọn skin, kiểm tra tên người chơi. |
| **Một phiên chơi / ứng dụng** | Khi session kết thúc hoặc ứng dụng thoát. | Dịch vụ giữ kết nối dài hạn, thao tác nền có owner persistent. |

Điểm quyết định là **khi nào kết quả không còn hữu ích**, không chỉ khi nào Unity hủy một object.

### Phân biệt OnDisable và OnDestroy

- `OnDisable` xảy ra khi một component đang active/enabled bị disable, khi GameObject/parent mất trạng thái active, khi object bị destroy hoặc scene unload theo vòng đời thích hợp. Nó có thể chạy **nhiều lần**.
- `OnDestroy` là kết thúc vòng đời instance, không được gọi mỗi lần tắt/bật.
- `MonoBehaviour.destroyCancellationToken` bị hủy khi **MonoBehaviour bị destroy**, **không** khi chỉ bị disable.
- Khi dùng **object pooling**, prefab thường chỉ `SetActive(false)` chứ không destroy; vì vậy chỉ dùng destroy token có thể khiến công việc của một lượt spawn cũ tiếp tục sang lượt spawn mới.

Ví dụ, khi một panel bị ẩn, kết quả tải về sau đó có thể không còn phù hợp. Hãy hủy trong `OnDisable`. Với một dịch vụ cần sống trong trạng thái inactive để hoàn tất ghi dữ liệu, hủy ở `OnDisable` lại có thể **quá sớm**; lúc này cần owner và chính sách riêng.

## 3. Coroutine: Unity quản lý tiến độ theo frame, nhưng bạn vẫn cần kiểm soát

`IEnumerator` + `StartCoroutine` phù hợp với các chuỗi thao tác đợi theo frame và hiệu ứng gameplay. Coroutine **không phải thread nền**; code C# chạy trước/giữa các `yield` vẫn chạy trên luồng thực thi Unity, do đó một vòng lặp nặng trong coroutine vẫn có thể làm đứng frame.

### 3.1. Sự khác nhau giữa tắt component và tắt GameObject

| Hành động | Coroutine đang chạy trên MonoBehaviour đó |
| --- | --- |
| `enabled = false` trên component | **Không tự dừng** chỉ vì component disabled. |
| `gameObject.SetActive(false)` làm GameObject không còn active | Unity dừng coroutine gắn với GameObject đó. Bật lại không tự tiếp tục coroutine cũ. |
| `Destroy(component)` hoặc hủy GameObject chứa component | Coroutine của component bị dừng. |
| Scene chứa object bị unload | Các object bị hủy; coroutine trên component bị hủy theo đó. |
| `StopCoroutine(handle)` | Dừng **một** coroutine đã bắt đầu trên MonoBehaviour đó. |
| `StopAllCoroutines()` | Dừng các coroutine của **chính MonoBehaviour gọi hàm**, không phải mọi coroutine trong game. |

Nguồn: [Unity 6 — Write and run coroutines](https://docs.unity.com/en-us/engine/6000.3/manual/scripting/coroutines-section/coroutines).

### 3.2. Ví dụ: hủy đếm ngược khi UI bị tắt

Tạo script `CountdownBanner.cs`:

~~~csharp
using System.Collections;
using UnityEngine;

public sealed class CountdownBanner : MonoBehaviour
{
    [SerializeField, Min(0f)]
    private float delaySeconds = 3f;

    private Coroutine running;

    private void OnEnable()
    {
        running = StartCoroutine(ShowLater());
    }

    private IEnumerator ShowLater()
    {
        yield return new WaitForSeconds(delaySeconds);

        if (this == null || !isActiveAndEnabled)
            yield break;

        Debug.Log("Banner vẫn hoạt động: hiển thị thông báo.", this);
        running = null;
    }

    private void OnDisable()
    {
        if (running == null)
            return;

        StopCoroutine(running);
        running = null;
    }
}
~~~

Cách kiểm tra:

1. Gắn script lên GameObject `Banner` đang active.
2. Bấm Play, **tắt checkbox của riêng component** trước khi đủ 3 giây.
3. Vì `OnDisable` gọi `StopCoroutine`, thông báo không được xuất hiện.
4. Bật component lại; một coroutine **mới** bắt đầu.

**Lưu ý:** script dùng `WaitForSeconds` dựa trên **scaled time** (chịu ảnh hưởng của `Time.timeScale`). Nếu game pause bằng `Time.timeScale = 0`, thời gian chờ có thể không tiến triển như mong đợi; dùng `WaitForSecondsRealtime` khi muốn chờ theo thời gian thực.

Không gọi `StopCoroutine(null)`, vì thao tác này có thể ném exception. Nếu cần dừng đúng một coroutine, giữ `Coroutine handle` như ví dụ; tránh lạm dụng `StopAllCoroutines` vì nó có thể vô tình dừng các tác vụ khác do cùng component quản lý.

### 3.3. Khi coroutine gọi một tác vụ bên ngoài

Dừng coroutine chỉ dừng **luồng tiếp diễn của coroutine**. Nếu coroutine đã khởi chạy một HTTP request, SDK callback hoặc tác vụ không thuộc cơ chế coroutine, `StopCoroutine` **không tự cam kết hủy hoạt động bên dưới**. Bạn còn phải dùng API hủy/giải phóng của chính hệ thống đó khi phù hợp.

Ví dụ, khi tải một prefab từ một package quản lý tài nguyên, phải quản lý cả **operation handle**, quyền sở hữu đối tượng instantiate và lệnh giải phóng; dừng coroutine đang chờ không đồng nghĩa mọi tài nguyên đã được trả lại.

## 4. Task/async-await và CancellationTokenSource

Trong C#, `Task` biểu diễn một công việc có thể hoàn tất sau đó; `await` cho phép viết luồng bất đồng bộ mà không phải chặn thread khi đang chờ. Nhưng `Task` thường **không biết GameObject hay scene nào đã tạo nó**. Nếu API hỗ trợ hủy, hãy truyền `CancellationToken` từ owner.

### 4.1. Bốn thành phần cơ bản

| Thành phần | Ý nghĩa |
| --- | --- |
| `CancellationTokenSource` (CTS) | Chủ sở hữu phát tín hiệu yêu cầu hủy bằng `Cancel()`. |
| `CancellationToken` | Giá trị được truyền cho công việc; bên nhận kiểm tra `IsCancellationRequested` hoặc `ThrowIfCancellationRequested()`. |
| `OperationCanceledException` / `TaskCanceledException` | Ngoại lệ dự kiến khi thao tác tôn trọng token và dừng do hủy. |
| `Dispose()` của CTS | Giải phóng tài nguyên/registration của source sau khi nó không còn được dùng; **không thay cho `Cancel()`**. |

**Hủy thường là hợp tác (cooperative cancellation)**: `Cancel` báo “không cần nữa”, không tự ép mọi đoạn code đang chạy hoặc API bên thứ ba dừng ngay tức khắc. Nếu bạn không truyền/kiểm tra token, công việc vẫn có thể chạy đến hết.

### 4.2. Ví dụ đầy đủ: mỗi lần UI bật có một Task riêng

Tạo file `DelayedStatusTask.cs`:

~~~csharp
using System;
using System.Threading;
using System.Threading.Tasks;
using UnityEngine;

public sealed class DelayedStatusTask : MonoBehaviour
{
    private CancellationTokenSource activeRequest;

    private void OnEnable()
    {
        // Mỗi lượt enable sở hữu một request mới.
        var source = new CancellationTokenSource();
        activeRequest = source;

        // Điểm khởi chạy fire-and-forget có chủ đích:
        // phương thức bên trong bắt cancellation và lỗi thật.
        _ = RunAsync(source);
    }

    private async Task RunAsync(CancellationTokenSource source)
    {
        try
        {
            // Chờ 3 giây thời gian thực; không phụ thuộc timeScale.
            await Task.Delay(3000, source.Token);

            // Kiểm tra lại sau await, trước khi dùng Unity object.
            source.Token.ThrowIfCancellationRequested();

            if (this == null || !isActiveAndEnabled)
                return;

            Debug.Log("UI vẫn mở: đã hoàn tất chờ.", this);
        }
        catch (OperationCanceledException)
            when (source.IsCancellationRequested)
        {
            // Người dùng đã đóng UI: đây là kết quả bình thường.
        }
        catch (Exception ex)
        {
            // Lỗi thật cần được ghi nhận/đưa vào xử lý.
            Debug.LogException(ex);
        }
        finally
        {
            // Không xóa request mới nếu request cũ hoàn tất muộn.
            if (ReferenceEquals(activeRequest, source))
                activeRequest = null;

            // Chỉ dispose sau khi phương thức dùng source kết thúc.
            source.Dispose();
        }
    }

    private void OnDisable()
    {
        // Không dispose ở đây khi RunAsync còn đang sử dụng source.
        activeRequest?.Cancel();
    }

    private void OnDestroy()
    {
        // Thêm lớp bảo vệ ở cuối vòng đời object.
        activeRequest?.Cancel();
    }
}
~~~

**Vì sao không dispose CTS ngay trong OnDisable?** Task có thể còn chờ xử lý hủy. Trong mẫu trên, chính `RunAsync` sở hữu bước `finally` và dispose CTS khi nó đã kết thúc. `OnDisable` chỉ gửi tín hiệu. Điều này tránh những race liên quan đến việc giải phóng source trong khi các thao tác còn sử dụng nó.

**Vì sao so sánh `ReferenceEquals(activeRequest, source)`?** Người dùng có thể tắt UI rồi bật lại rất nhanh. Khi đó request mới thay thế field `activeRequest`, trong khi request cũ đang xử lý cancellation. `finally` của request cũ không được xóa nhầm source mới.

**Vì sao kiểm tra `isActiveAndEnabled` sau `await`?** Một tác vụ có thể đã hoàn thành ngay trước lúc UI bị tắt. Token giúp yêu cầu hủy, còn kiểm tra trạng thái và phiên request giúp tránh dùng kết quả lỗi thời.

Ví dụ này bắt đầu `Task.Delay` trên Unity main thread. Với `await Task.Delay` thông thường, continuation trở về **SynchronizationContext** mà phương thức đã capture; trong Unity, code bắt đầu ở main thread thường được đưa về main thread theo vòng update. **Không giả định mọi Task đều tiếp tục trên main thread**, đặc biệt nếu dùng `Task.Run`, `ConfigureAwait(false)` hoặc một API thư viện đổi scheduler/thread. Chỉ truy cập GameObject, UI, Transform, physics/scene Unity API từ luồng được Unity hỗ trợ.

### 4.3. Tránh async void không kiểm soát

Không ưu tiên:

~~~csharp
private async void Start()
{
    await Task.Delay(3000);
    UpdateUI();
}
~~~

Thay bằng:

- Phương thức trả `Task` hoặc `Awaitable` để gọi có thể theo dõi kết quả/exception.
- Một **điểm khởi chạy có quản lý** ở `OnEnable`/nút UI, dùng CTS và `try/catch` như ví dụ.
- Nếu một event handler bắt buộc có kiểu `void`, bắt exception trong một wrapper và không để bất kỳ tác vụ nào cập nhật object đã chết.

Đừng chỉ dùng `try/catch(Exception)` rồi bỏ qua toàn bộ lỗi. **Cancellation bình thường cần phân biệt với lỗi mạng, lỗi dữ liệu, lỗi null hoặc lỗi do API không tương thích**.

## 5. Unity Awaitable và token hủy do engine cung cấp

Unity 6 có `UnityEngine.Awaitable` để hỗ trợ `async/await` theo cơ chế phù hợp với Unity. Các API như `Awaitable.NextFrameAsync` và `Awaitable.WaitForSecondsAsync` nhận `CancellationToken`. Theo tài liệu, `Awaitable` thường được pool, nên **không an toàn khi await cùng một Awaitable nhiều lần**. Mỗi yêu cầu nên nhận một Awaitable riêng và có owner rõ ràng.

### 5.1. destroyCancellationToken: hủy khi MonoBehaviour bị destroy

Unity cung cấp `MonoBehaviour.destroyCancellationToken`. Đây là token bị cancel khi **component bị destroy**. Nên **lưu token trước khi hủy object**, ví dụ trong `Awake`; sau khi object bị hủy, không cố truy xuất lại property từ managed wrapper cũ.

Tạo `DestroyBoundAwaitable.cs`:

~~~csharp
using System;
using System.Threading;
using UnityEngine;

public sealed class DestroyBoundAwaitable : MonoBehaviour
{
    private CancellationToken lifetimeToken;

    private void Awake()
    {
        // Cache trong lúc MonoBehaviour còn sống.
        lifetimeToken = destroyCancellationToken;
    }

    private void Start()
    {
        // Mỗi lần gọi tạo một Awaitable mới.
        _ = AnnounceLaterAsync();
    }

    private async Awaitable AnnounceLaterAsync()
    {
        try
        {
            await Awaitable.WaitForSecondsAsync(
                2f, lifetimeToken);

            lifetimeToken.ThrowIfCancellationRequested();

            if (this == null)
                return;

            Debug.Log("Object vẫn tồn tại sau thời gian chờ.", this);
        }
        catch (OperationCanceledException)
            when (lifetimeToken.IsCancellationRequested)
        {
            // Hủy object: không cập nhật object cũ.
        }
        catch (Exception ex)
        {
            Debug.LogException(ex);
        }
    }
}
~~~

**Giới hạn quan trọng:** `destroyCancellationToken` **không tự hủy khi component `enabled = false` hoặc khi prefab chỉ bị `SetActive(false)` để đưa về pool**. Nếu hành vi chỉ có ý nghĩa trong lúc GameObject active, cần một CTS theo **chu kỳ OnEnable/OnDisable**, tương tự ví dụ `DelayedStatusTask`.

Unity còn có `Application.exitCancellationToken` để báo hủy khi thoát Play Mode trong Editor hoặc khi ứng dụng thoát thông thường. Token này phù hợp với các công việc có vòng đời cấp ứng dụng; trên di động, ứng dụng có thể bị tạm dừng hoặc bị hệ điều hành kết thúc đột ngột mà callback thoát không bảo đảm sẽ chạy. Không xem exit token như hệ thống save game hay bảo đảm ghi dữ liệu trước khi tiến trình bị kill.

### 5.2. Chọn Task hay Awaitable?

| Đặc điểm | `Task` (.NET) | `Awaitable` (Unity) |
| --- | --- | --- |
| Mục tiêu | API async chung trong .NET, HTTP, I/O, thư viện ngoài. | Thao tác Unity có hỗ trợ async và chờ theo player loop/frame. |
| Continuation | Theo Task scheduler/synchronization context, có thể khác main thread. | Unity quy định vị trí continuation theo API; những Awaitable của Unity thường tiếp tục trên main thread, trừ thao tác đổi thread rõ ràng. |
| Await nhiều lần | Một Task có thể được await nhiều lần. | **Không await cùng một Awaitable nhiều lần** vì pooling. |
| Hủy | Token nếu API hỗ trợ; không mặc định gắn với object Unity. | Nhiều API nhận token; có thể cancel Awaitable tương ứng theo API. |
| Khi dùng | Dịch vụ .NET hoặc hàm async cần trả kết quả/exception theo Task. | Chờ frame, timer hoặc API Unity được thiết kế trả Awaitable. |

Ví dụ khi thao tác API Unity từ background thread: `await Awaitable.MainThreadAsync()` trước khi gọi `Instantiate`/`SceneManager`/thay đổi `Transform`. Việc hủy và quay về main thread là **hai yêu cầu khác nhau**: token đảm bảo công việc không còn cần thiết, còn main thread đảm bảo API được gọi đúng ngữ cảnh.

### 5.3. Phân biệt hai loại thời gian chờ

- `Task.Delay(milliseconds, token)`: chờ theo **thời gian thực**, không theo `Time.timeScale`.
- `yield return new WaitForSeconds(seconds)`: chờ theo **scaled game time**.
- `yield return new WaitForSecondsRealtime(seconds)`: chờ theo **unscaled real time**.
- Với `Awaitable.WaitForSecondsAsync` và các API khác, kiểm tra **ngữ nghĩa thời gian của đúng phiên bản Editor**. Không dùng một timer “3 giây” nếu không biết nó chịu ảnh hưởng pause hay không.

Đừng dùng `Task.Delay(1)` như cách chắc chắn chờ đúng một frame. Nếu cần “frame kế tiếp”, dùng `yield return null` hoặc `Awaitable.NextFrameAsync(token)` theo mô hình đang dùng.

## 6. Kết hợp nhiều nguyên nhân hủy: linked token

Một công việc có thể phải dừng khi **một trong nhiều điều kiện** xảy ra: người dùng đóng panel, MonoBehaviour bị destroy, ứng dụng thoát hoặc request mới thay thế request cũ. `CancellationTokenSource.CreateLinkedTokenSource` tạo source được cancel khi **bất kỳ token nguồn nào** bị hủy.

Ví dụ mẫu rút gọn trong một phương thức `async Task`:

~~~csharp
using System;
using System.Threading;
using System.Threading.Tasks;
using UnityEngine;

public sealed class LinkedLifetimeExample : MonoBehaviour
{
    private CancellationToken destroyToken;

    private void Awake()
    {
        destroyToken = destroyCancellationToken;
    }

    // requestToken do caller sở hữu (ví dụ panel UI).
    public async Task DoWorkAsync(CancellationToken requestToken)
    {
        using (var linked = CancellationTokenSource.CreateLinkedTokenSource(
            requestToken,
            destroyToken,
            Application.exitCancellationToken))
        {
            try
            {
                await Task.Delay(3000, linked.Token);
                linked.Token.ThrowIfCancellationRequested();

                if (this == null)
                    return;

                Debug.Log("Công việc còn hợp lệ.", this);
            }
            catch (OperationCanceledException)
                when (linked.IsCancellationRequested)
            {
                // Người dùng hủy, object bị destroy hoặc app thoát.
            }
        }
    }
}
~~~

**Trách nhiệm:**

- `requestToken` do caller tạo; caller quyết định lúc nào request bị thay thế và cancel source tương ứng.
- `destroyToken` do Unity quản lý; không dispose token này.
- `Application.exitCancellationToken` do Unity quản lý.
- **Linked CTS** do `DoWorkAsync` tạo; nó được dispose sau khi phương thức kết thúc.
- Không dispose source mà người khác sở hữu. **Chỉ dispose CTS do bạn tạo và sở hữu**, không cố `Dispose()` trên một `CancellationToken`.

Khi một trong ba token bị cancel, `Task.Delay` kết thúc bằng cancellation và không đi tới phần cập nhật kết quả. Tuy nhiên, nếu bạn gọi một thư viện **không hỗ trợ token**, cancellation có thể chỉ ngăn bạn dùng kết quả, chứ **không dừng thật sự** thao tác dưới nền.

## 7. Hủy khi chuyển scene: object scene và manager persistent khác nhau

### 7.1. Script thuộc scene đang bị unload

Với `LoadSceneMode.Single`, Unity thay scene cũ và hủy các GameObject thông thường của scene đó. Khi script sở hữu công việc cũng bị hủy, có thể:

- Dừng coroutine trên chính `MonoBehaviour` đó theo vòng đời Unity.
- Dùng `OnDisable` hoặc `OnDestroy` để cancel CTS tự tạo.
- Truyền `destroyCancellationToken` vào API chờ có hỗ trợ token.
- Không giữ callback của script scene cũ trong một static event hoặc singleton lâu dài.

Với **Additive**, unload một scene chỉ hủy các GameObject của **scene bị unload**, còn object thuộc scene khác có thể vẫn sống. Nếu một tác vụ thuộc `DungeonRoomA`, đừng chỉ dựa vào việc active scene thay đổi để đoán nó đã kết thúc.

### 7.2. Manager DontDestroyOnLoad không tự hủy

Một manager đặt trong `DontDestroyOnLoad` **không bị hủy khi scene thay đổi**, nên `destroyCancellationToken` của manager vẫn **chưa** bị cancel. Nhưng tác vụ mà manager thực hiện cho HUD của scene cũ phải được hủy khi rời scene đó.

Do đó cần khái niệm **scene-scoped cancellation**:

~~~text
Persistent GameSession
├── Vòng đời application → Application.exitCancellationToken
├── Vòng đời manager → destroyCancellationToken
└── Công việc riêng của Level01
    ├── Bắt đầu → tạo CancellationTokenSource riêng
    ├── Người chơi rời Level01 → Cancel ngay
    ├── Level01 bị unload → Cancel (lớp dự phòng)
    └── Task kết thúc → Dispose CTS, bỏ tham chiếu Level01
~~~

**Nên hủy tại thời điểm chủ động bắt đầu chuyển scene** (trước `LoadScene`) khi có thể, thay vì chỉ đợi `sceneUnloaded`. Callback unload hữu ích làm lớp phòng vệ, đặc biệt nếu scene có thể được unload từ nơi khác.

### 7.3. Ví dụ: request của manager gắn với một scene

Tạo `SceneScopedRequestRunner.cs`. Script này **chỉ minh họa một request 5 giây**, không gọi HTTP hoặc tải tài nguyên thật:

~~~csharp
using System;
using System.Threading;
using System.Threading.Tasks;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SceneScopedRequestRunner : MonoBehaviour
{
    private Scene ownerScene;
    private CancellationTokenSource currentRequest;

    private void Awake()
    {
        // Gắn vào một root GameObject, không đặt dưới Player/HUD.
        DontDestroyOnLoad(gameObject);
    }

    private void OnEnable()
    {
        SceneManager.sceneUnloaded += OnSceneUnloaded;
    }

    // Gọi từ một controller thuộc scene cần dữ liệu.
    public void BeginForScene(Scene scene)
    {
        CancelCurrent(); // Yêu cầu cũ không còn quyền cập nhật.

        ownerScene = scene;
        var source = new CancellationTokenSource();
        currentRequest = source;

        _ = SimulateRequestAsync(source, scene);
    }

    // Gọi ngay trước lệnh chuyển scene khi biết sắp rời màn.
    public void BeforeLeavingScene()
    {
        CancelCurrent();
    }

    private async Task SimulateRequestAsync(
        CancellationTokenSource source, Scene scene)
    {
        try
        {
            await Task.Delay(5000, source.Token);
            source.Token.ThrowIfCancellationRequested();

            // Scene mới bị unload hoặc source bị thay thế?
            if (!scene.isLoaded ||
                !ReferenceEquals(currentRequest, source))
            {
                return;
            }

            Debug.Log(
                "Request của scene " + scene.name +
                " vẫn hợp lệ.",
                this);
        }
        catch (OperationCanceledException)
            when (source.IsCancellationRequested)
        {
            // Scene unload hoặc bắt đầu chuyển scene.
        }
        catch (Exception ex)
        {
            Debug.LogException(ex);
        }
        finally
        {
            if (ReferenceEquals(currentRequest, source))
                currentRequest = null;

            source.Dispose();
        }
    }

    private void OnSceneUnloaded(Scene scene)
    {
        if (scene == ownerScene)
            CancelCurrent();
    }

    private void CancelCurrent()
    {
        currentRequest?.Cancel();
    }

    private void OnDisable()
    {
        SceneManager.sceneUnloaded -= OnSceneUnloaded;
        CancelCurrent();
    }

    private void OnDestroy()
    {
        CancelCurrent();
    }
}
~~~

Trong script của `Level01`, gọi một lần:

~~~csharp
using UnityEngine;

public sealed class LevelRequestStarter : MonoBehaviour
{
    [SerializeField] private SceneScopedRequestRunner runner;

    private void Start()
    {
        if (runner != null)
            runner.BeginForScene(gameObject.scene);
    }
}
~~~

Với game chuyển Level qua menu hay cổng, script điều phối gọi `runner.BeforeLeavingScene()` **trước khi gọi `SceneManager.LoadScene(...)`. Nếu bạn không có cơ hội gọi, `sceneUnloaded` là phương án dự phòng.

**Điểm quan trọng:** `SceneScopedRequestRunner` chỉ dùng giá trị `Scene` để xác nhận kết quả có còn thuộc đúng màn. Nếu cần cập nhật `HUD`, hãy bind một tham chiếu UI từ **scene hiện tại** và xóa/unbind khi rời scene. Ngay trước khi cập nhật, kiểm tra **request còn mới**, `scene.isLoaded` và tham chiếu Unity object `view != null`. Trong hệ thống có prefab spawn trễ, còn cần kiểm tra **ID instance/current binding**. Không giữ `Transform` hoặc `MonoBehaviour` của Level01 trong manager mà không có chính sách clear/rebind.

**Chú ý:** ví dụ này giả định một request tại một thời điểm; nếu game tải đồng thời nhiều scene additive, bạn cần **một owner/CTS trên mỗi scene hoặc mỗi request** thay vì dùng một field `currentRequest` chung. Mọi request phải được hủy riêng theo scene sở hữu nó.

## 8. Race condition: request cũ hoàn tất sau request mới

Hủy công việc vẫn chưa đủ nếu API đang chạy **không hỗ trợ hủy**. Ví dụ người chơi chọn skin `Blue`, sau đó chọn `Red`, trong khi request Blue về chậm hơn request Red. Nếu đều cập nhật UI không kiểm tra, cuối cùng UI có thể hiển thị Blue dù lựa chọn mới nhất là Red.

Một cách phòng vệ phổ biến là **version/generation**:

~~~csharp
using System.Threading.Tasks;
using UnityEngine;

public sealed class SkinPreviewRequest : MonoBehaviour
{
    private int version;

    public void RequestPreview(string skinId)
    {
        int myVersion = ++version;
        _ = SimulatePreviewAsync(skinId, myVersion);
    }

    private async Task SimulatePreviewAsync(
        string skinId, int myVersion)
    {
        // Giả lập một SDK không nhận CancellationToken.
        await Task.Delay(2000);

        if (this == null ||
            !isActiveAndEnabled ||
            myVersion != version)
        {
            return;
        }

        Debug.Log("Hiển thị skin mới nhất: " + skinId, this);
    }

    private void OnDisable()
    {
        // Vô hiệu hóa mọi request đã phát trước đó.
        version++;
    }
}
~~~

Version **không thực sự dừng** `Task.Delay`, nhưng ngăn kết quả lỗi thời được áp dụng. Trong sản phẩm thật, nên kết hợp:

1. **CancellationTokenSource** nếu API có hỗ trợ.
2. **Version check** nếu có thể xuất hiện kết quả trễ hoặc thư viện không phản hồi cancel.
3. **Kiểm tra scene và object** tại thời điểm đưa kết quả vào UI/scene.
4. **Giải phóng handle/tài nguyên** của những request đã bị bỏ.

Lưu ý `version` là bộ đếm **theo instance**, không phải ID save game; nếu hệ thống có nhiều panel/nhân vật, mỗi owner phải có state request riêng. Với request hoàn tất sau khi owner bị destroy, `this == null` giúp tránh truy cập đối tượng Unity đã chết, nhưng không thay thế xử lý cancellation và resource cleanup.

## 9. Hủy không đồng nghĩa thao tác nền đã dừng hoặc đã rollback

Phần này quan trọng với **Addressables**, `UnityWebRequest`, `SceneManager.LoadSceneAsync`, SDK mạng và các dịch vụ tải tài nguyên.

| Thao tác | `Cancel` có nghĩa gì? | Điều phải quản lý thêm |
| --- | --- | --- |
| `Task.Delay(token)` | Token làm Task chờ kết thúc với cancellation. | CTS có owner và được dispose sau khi hoàn thành. |
| `Awaitable.WaitForSecondsAsync(..., token)` | Khi API tôn trọng token, continuation nhận cancellation. | Bắt `OperationCanceledException`; không dùng Awaitable đã await xong nhiều lần. |
| `Coroutine` của MonoBehaviour | `StopCoroutine` dừng phần tiếp diễn của coroutine. | API khác mà coroutine đã khởi chạy có thể còn hoạt động. |
| `SceneManager.LoadSceneAsync` | Không tự suy ra “hủy token” sẽ đảo ngược một scene load đang diễn ra. | Tổ chức transition, giới hạn click lặp, xử lý scene đã load và unload nếu không còn cần. |
| Request HTTP/SDK mạng | Phụ thuộc khả năng cancellation/abort do API cụ thể cung cấp. | Abort/dispose response, xử lý kết quả trễ và lỗi mạng. |
| Asset/Addressables load | Hủy chờ ở caller không mặc định giải phóng asset/instance/handle. | Giải phóng đúng handle qua API quản lý tài nguyên và kiểm tra vòng đời owner. |
| Công việc CPU trên `Task.Run` | Token chỉ hữu ích nếu code kiểm tra token thường xuyên. | Không thao tác Unity API trên background thread; theo dõi hoàn thành/exception. |

**Không hứa rằng cancel sẽ rollback tác dụng phụ đã thực hiện.** Nếu người chơi vừa nhấn mua item và request đã được server xử lý, hủy chờ UI không tự hoàn tiền hoặc hủy giao dịch. Tương tự, nếu prefab đã Instantiate, hủy phần chờ phía sau không tự Destroy instance đó. Công việc phải có quy tắc **commit**, **cleanup** và **idempotency** theo nghiệp vụ.

### Một luồng tải prefab an toàn về mặt kiến trúc

~~~text
Level01 yêu cầu load prefab
       │
       ▼
Lấy owner token + request generation
       │
       ▼
Chờ API tải (truyền token nếu API hỗ trợ)
       │
       ├─ Người chơi đổi scene → Cancel / đánh dấu request lỗi thời
       │
       ▼
API trả kết quả
       │
       ├─ Kết quả lỗi thời? → release asset/handle, không Instantiate
       │
       └─ Kết quả còn hợp lệ?
             ├─ Chuyển về Unity main thread nếu cần
             ├─ Kiểm tra scene còn loaded, owner còn sống
             ├─ Instantiate/bind prefab đúng scene
             └─ Bàn giao quyền sở hữu và cleanup cho hệ thống phù hợp
~~~

Nếu API tải không thực sự hủy hoạt động, **vẫn phải thu hồi kết quả khi nó trở về**. Với asset management có reference counting, “không còn sử dụng” phải được biểu đạt bằng cách giải phóng handle đúng quy tắc của package, không chỉ gán biến = `null`.

## 10. Các sai lầm thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `MissingReferenceException` sau khi đổi scene | Task trả về và truy cập component/HUD cũ. | Cancel theo scene, gỡ reference và bind lại object trong scene mới. |
| Tắt checkbox script mà coroutine vẫn chạy | `enabled = false` không tự dừng coroutine. | `StopCoroutine` trong `OnDisable` nếu task thuộc lượt enabled. |
| Tắt GameObject rồi bật lại nhưng countdown không tiếp tục | `SetActive(false)` dừng coroutine; bật lại không phục hồi nó. | Tạo coroutine mới trong `OnEnable` hoặc giữ trạng thái tiến độ riêng. |
| Bấm nút hai lần rồi kết quả cũ đè kết quả mới | Nhiều request cùng chạy, thiếu token/generation. | Cancel request cũ và check version sau mỗi await. |
| Tắt UI rồi Task vẫn ghi log hoặc tạo object | CTS chưa cancel, hoặc code không kiểm tra token sau await. | Có owner trong `OnEnable/OnDisable`, truyền token, kiểm tra trạng thái. |
| Hủy manager nhưng Task vẫn gọi callback | API không dùng destroy token/CTS. | Truyền token và dọn callback/handle trong vòng đời. |
| Có `OperationCanceledException` trong Console khi người chơi đóng panel | Cancellation là ngoại lệ dự kiến nhưng không được xử lý. | Catch riêng cancellation; không nuốt lỗi thật. |
| Game chuyển scene additive nhưng loader của room cũ còn chạy | Persistent manager chưa biết scene nào sở hữu request. | Gắn CTS với `Scene`/ID room, cancel khi room unload. |
| Coroutine bị dừng nhưng request mạng còn chạy | `StopCoroutine` chỉ dừng iterator, không đảm bảo abort hoạt động khác. | Dùng API cancellation/abort và giải phóng resource theo thư viện. |
| Task cập nhật Unity object từ thread nền | `Task.Run`/`ConfigureAwait(false)` hoặc API thư viện đổi thread. | Chuyển về Unity main thread trước khi truy cập GameObject/Transform/UI. |
| Tăng memory sau nhiều lần chuyển level | Task/handle/listener còn sống, prefab/asset đã tải không release. | Profiler, logs theo request ID, kiểm tra cleanup của owner. |
| Game pause nhưng timer vẫn hết hạn | `Task.Delay` theo thời gian thực, không theo `Time.timeScale`. | Chọn `WaitForSeconds`/scaled timer khi cần pause được. |
| Stop Play Mode mà background Task vẫn còn | Task không có token thuộc phiên Play/application. | Kết hợp `Application.exitCancellationToken`, dọn nguồn và reset static. |

## 11. Quy trình phát triển và kiểm thử

### 11.1. Checklist thiết kế trước khi viết code

Trước mỗi yêu cầu bất đồng bộ, trả lời:

1. **Owner là ai?** GameObject, UI, scene, request, session hay application?
2. **Khi nào kết quả hết giá trị?** OnDisable, OnDestroy, SceneUnloaded, chuyển level, request khác hay timeout?
3. **API có hỗ trợ cancellation không?** Nếu không, ai bỏ kết quả trễ và ai cleanup?
4. **Ai sở hữu CTS và dispose?** Không tạo source rồi mất tham chiếu; không dispose source của bên khác.
5. **Có tham chiếu Unity object qua await không?** Phải xác nhận nó còn sống và đúng scene hiện tại.
6. **Có thể có hai request đồng thời không?** Có generation ID hoặc chính sách “latest wins” hay không?
7. **Continuation chạy ở thread nào?** Không gọi các API Unity chỉ dành cho main thread từ background thread.
8. **Khi task bị hủy, code vẫn xử lý lỗi thật chứ?** Tách cancellation khỏi exception khác.
9. **Tác vụ có giữ asset, file, network operation hay đăng ký sự kiện không?** Phải có bước release/abort/unsubscribe.
10. **Làm sao test?** Đổi scene, disable UI, destroy object, double tap, thử thiết bị đích và dùng Profiler.

### 11.2. Bảng thử nghiệm trong Unity Editor

| Ca kiểm thử | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Chờ bình thường | Mở UI ít nhất 3 giây, không tắt. | `DelayedStatusTask` log hoàn tất đúng một lần. |
| Disable sớm | Tắt component/UI sau khoảng 1 giây. | Không log hoàn tất; cancellation không bị coi là lỗi. |
| Enable lại ngay | Tắt rồi bật lại trước khi request cũ kết thúc. | Chỉ request thuộc lượt enable mới có quyền cập nhật. |
| Destroy UI | `Destroy(gameObject)` khi vẫn đang chờ. | Không truy cập UI đã hủy, không `MissingReferenceException`. |
| Chuyển scene Single | Level01 → Menu khi request chưa xong. | Request scene cũ cancel, không tạo prefab trong Menu. |
| Chuyển scene Additive | Unload đúng room đang có request. | Chỉ request của room bị unload phải cancel; room khác vẫn hoạt động. |
| Request mới | Nhấn chọn skin Blue rồi Red trước khi Blue hoàn thành. | Chỉ Red được cập nhật (latest wins). |
| Pause game | `Time.timeScale = 0` khi timer đang chạy. | Kết quả đúng theo loại thời gian đã chọn: scaled khác realtime. |
| Thoát Play Mode | Stop Play khi Task đang chờ. | Không còn callback không mong muốn sau khi phiên Play kết thúc. |
| Build Android/iOS | Đưa app vào nền, đổi scene nhanh, mạng chậm. | Không crash, giữ bộ nhớ ổn định, không cập nhật UI đã dỡ. |

Ghi trong bản debug **request ID**, **scene**, thời điểm bắt đầu/kết thúc, trạng thái hoàn tất/hủy và lý do hủy. Không để các log dài này chạy trên mọi frame của bản phát hành vì có thể làm sai kết quả đo CPU/GC.

### 11.3. Debug bất đồng bộ theo sơ đồ trách nhiệm

~~~mermaid
flowchart TD
    Start["Bắt đầu thao tác"]
    Own["Xác định owner + tạo CTS/Coroutine"]
    Work["Chạy thao tác"]
    Cancel{"Owner không còn cần kết quả?"}
    Stop["Cancel / Stop / bỏ kết quả"]
    Check{"Kết quả còn mới và owner còn sống?"}
    Apply["Áp dụng trên Unity main thread"]
    Cleanup["finally / cleanup / release handle"]
    Start --> Own --> Work --> Cancel
    Cancel -- Có --> Stop --> Cleanup
    Cancel -- Không --> Check
    Check -- Không --> Stop
    Check -- Có --> Apply --> Cleanup
~~~

**Không đặt toàn bộ cleanup chỉ sau dòng `await` cuối cùng.** Nếu thao tác ném exception hoặc bị cancel, đoạn code thường ở sau `await` có thể không chạy; dùng `finally` hoặc cơ chế dispose/release do API cung cấp.

## 12. Bài thực hành: tải thông báo vật phẩm trong game 2D

### Bối cảnh

Bạn làm game 2D trên Unity có:

- Scene `MainMenu` và `Level01`.
- GameObject `InventoryPanel` trong `Level01`, có script tải thông tin vật phẩm và một ô UI trạng thái.
- Dữ liệu vật phẩm được giả lập bằng `Task.Delay(3000)`, nghĩa là **mất 3 giây thời gian thực** để nhận phản hồi.
- Người chơi có thể đóng panel bằng `SetActive(false)`, chuyển scene bằng `LoadSceneMode.Single` hoặc bấm chọn hai vật phẩm liên tiếp.
- Tình huống thử: sau khi chọn vật phẩm A, chỉ **1 giây** sau người chơi đóng panel hoặc chuyển về `MainMenu`. Một lần khác, người chơi chọn A, **0,5 giây** sau chọn B; kết quả của A không được ghi đè B.
- Trong bản mở rộng, prefab nhân vật có thể được tái sử dụng bằng object pooling.

**Yêu cầu thực hiện:**

1. Định nghĩa rõ owner của request cho panel và chỉ ra **khi nào hủy**: OnDisable, OnDestroy, chuyển scene và request mới.
2. Viết một phiên bản bằng **Coroutine** với `Coroutine handle`, dừng trong `OnDisable`. Giải thích điều khác nhau giữa `enabled = false` và `SetActive(false)`.
3. Viết một phiên bản bằng **`Task` + `CancellationTokenSource`**, truyền token cho `Task.Delay`, catch `OperationCanceledException` và dispose CTS khi task kết thúc.
4. Chứng minh không có callback cập nhật UI sau khi panel bị hủy hoặc sau khi scene bị unload.
5. Thêm `requestVersion` hoặc cơ chế tương đương để đảm bảo **request mới nhất thắng**, kể cả với một API giả định không hỗ trợ cancellation.
6. Viết một ví dụ `Awaitable.WaitForSecondsAsync` sử dụng `destroyCancellationToken`. Chỉ ra vì sao giải pháp đó **chưa đủ** nếu prefab chỉ bị disable rồi đưa vào pool.
7. Nếu dùng manager `DontDestroyOnLoad`, đặt một CTS riêng cho công việc thuộc `Level01` và cancel trước khi `LoadScene` hoặc khi `sceneUnloaded` phát sự kiện.
8. Kiểm tra `Time.timeScale = 0`; ghi nhận khác biệt giữa `WaitForSeconds` và `Task.Delay`. Thử ít nhất một lần trên thiết bị đích nếu có.
9. Nêu cách cleanup tài nguyên nếu `Task.Delay` được thay bằng API tải prefab/asset thực tế; không mặc định cancel chờ sẽ tự release asset.

### Gợi ý tự đối chiếu

- Bài làm ghi rõ **vòng đời owner** và **ý nghĩa của cancellation**; không chỉ chèn `if (this != null)`.
- Coroutine được dừng khi component disabled nếu người học thiết kế OnDisable, vì Unity không tự dừng coroutine chỉ do `enabled = false`.
- `Task.Delay(3000, token)` nhận token; cancellation được catch riêng, lỗi khác không bị nuốt.
- CTS được dispose khi không còn tác vụ sử dụng; không dispose nhầm nguồn do bên khác quản lý.
- Khi panel bị tắt sau 1 giây, không có thông báo 3 giây xuất hiện.
- Khi bấm A rồi B cách 0,5 giây, request A không được quyền cập nhật UI sau khi B bắt đầu.
- Manager persistent không giữ `Transform`, `Text` hoặc `MonoBehaviour` scene cũ mà không có quy tắc clear và rebind.
- `destroyCancellationToken` giải quyết hủy **lúc destroy**, nhưng không đủ cho **disabled/pooled**.
- Khi API bên dưới không hỗ trợ hủy thật, kết quả lỗi thời vẫn được bỏ và resource handle được release.
- Cùng một luồng hoạt động ổn định trong Editor và bản build thiết bị đích, không phát sinh lỗi reference sau scene unload.

## 13. Tóm tắt áp dụng

| Nếu bạn đang... | Hãy ưu tiên... |
| --- | --- |
| Chờ một hiệu ứng/đếm ngược theo frame | Coroutine với handle, dừng theo vòng đời thích hợp. |
| Dùng API bất đồng bộ .NET có token | `Task` + `CancellationTokenSource`; truyền token qua mọi lời gọi hỗ trợ. |
| Dùng API async của Unity 6 | `Awaitable` + token, chỉ await mỗi Awaitable một lần và lưu ý main thread. |
| Muốn tác vụ dừng khi MonoBehaviour bị destroy | `destroyCancellationToken` đã cache trước khi hủy. |
| Muốn tác vụ dừng khi UI bị tắt hoặc prefab được pool | CTS theo chu kỳ `OnEnable/OnDisable`. |
| Làm việc với manager persistent qua nhiều scene | CTS theo **scene/request**, cancel khi transition và scene unload. |
| Chọn item/search nhiều lần | Cancel request cũ **và** kiểm tra generation/version trước khi áp dụng. |
| Tải asset/network/scene không hỗ trợ hủy hoàn toàn | Bỏ kết quả cũ, cleanup handle, không tạo object sai scene. |
| Rời Play Mode hoặc thoát ứng dụng | `Application.exitCancellationToken` khi phù hợp, kết hợp cleanup của service. |

**Tư duy quan trọng nhất:** đừng hỏi “`await` có chạy xong chưa?” trước tiên; hãy hỏi **“khi chạy xong, ai còn sở hữu kết quả và kết quả có còn thuộc scene/object hiện tại không?”**. Hủy theo vòng đời và kiểm tra kết quả tại thời điểm áp dụng giúp game tránh lỗi tham chiếu, giảm thao tác thừa và ổn định hơn trên thiết bị đích.

## Tài liệu tham khảo

1. Unity, [MonoBehaviour.destroyCancellationToken — Unity 6](https://docs.unity3d.com/ja/6000.0/ScriptReference/MonoBehaviour-destroyCancellationToken.html): token bị hủy khi MonoBehaviour bị destroy; phải cache trước khi hủy.
2. Unity, [Application.exitCancellationToken — Unity 6](https://docs.unity3d.com/cn/6000.0/ScriptReference/Application-exitCancellationToken.html): tín hiệu khi thoát Play Mode hoặc ứng dụng.
3. Unity, [Asynchronous programming with Awaitable — Unity 6.3](https://docs.unity.com/en-us/engine/6000.3/manual/scripting/programming-distribute-work-threads/async-await-support): `Awaitable` và mô hình async/await trong Unity.
4. Unity, [Awaitable API — Unity 6](https://docs.unity3d.com/cn/6000.0/ScriptReference/Awaitable.html): continuation, pooling, khả năng hủy.
5. Unity, [Awaitable.WaitForSecondsAsync — Unity 6](https://docs.unity3d.com/ja/current/ScriptReference/Awaitable.WaitForSecondsAsync.html): chờ bất đồng bộ với cancellation token.
6. Unity, [Awaitable.NextFrameAsync — Unity 6](https://docs.unity3d.com/cn/current/ScriptReference/Awaitable.NextFrameAsync.html): chờ frame kế tiếp.
7. Unity, [Write and run coroutines — Unity 6.3](https://docs.unity.com/en-us/engine/6000.3/manual/scripting/coroutines-section/coroutines): `StartCoroutine`, `StopCoroutine` và sự khác nhau giữa disable component/GameObject.
8. Unity, [MonoBehaviour.OnDisable — Unity 6](https://docs.unity3d.com/ja/6000.0/ScriptReference/MonoBehaviour.OnDisable.html): callback khi disabled, destroy, unload scene.
9. Unity, [SceneManager.UnloadSceneAsync — Unity 6](https://docs.unity3d.com/ja/6000.0/ScriptReference/SceneManagement.SceneManager.UnloadSceneAsync.html): vòng đời của các object thuộc scene bị unload.
10. Unity, [SceneManager.sceneUnloaded — Unity 6](https://docs.unity3d.com/ja/current/ScriptReference/SceneManagement.SceneManager-sceneUnloaded.html): sự kiện khi scene unload.
11. Unity, [Awaitable continuations and main thread — Unity 6](https://docs.unity3d.com/cn/6000.0/Manual/async-awaitable-continuations.html): ngữ cảnh thực thi callback async và chuyển thread.
12. Microsoft, [Cancellation in managed threads](https://learn.microsoft.com/en-us/dotnet/standard/threading/cancellation-in-managed-threads): mô hình hủy hợp tác và quyền sở hữu token.
13. Microsoft, [CancellationTokenSource](https://learn.microsoft.com/en-us/dotnet/api/system.threading.cancellationtokensource): tạo, cancel và dispose source.
14. Microsoft, [Task.Delay](https://learn.microsoft.com/en-us/dotnet/api/system.threading.tasks.task.delay): chờ theo thời gian thực với cancellation token.

> Các code block minh họa Unity 6 và C# thông dụng. Với Editor hoặc package khác, hãy xác minh chữ ký API, chính sách cancellation và xử lý exception trong bản build của chính dự án. Content QA chuyên môn sẽ được thực hiện ở STEP 6.
